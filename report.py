import argparse
import csv
import json
import math
import statistics
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx

from shared.arcade import llm_settings, setting
from shared.runtime import DATA
from shared.scenarios import GAMES, full_game

FIELDS = "game run step started_at ended_at latency_s input_tokens output_tokens cost_usd outcome retries model".split()


def p(values, percentile):
    return sorted(values)[max(0, math.ceil(len(values) * percentile) - 1)]


def stats(rows, elapsed, count):
    grouped = [[row for row in rows if row["run"] == str(n)] for n in range(1, count + 1)]
    if any(not group for group in grouped):
        raise RuntimeError("Each recorded run must contain model calls.")
    if any(row["input_tokens"] is None or row["output_tokens"] is None for row in rows):
        raise RuntimeError("A model call has no usage data. Fix the provider connection before rerunning.")
    avg = statistics.mean
    timings = [row["latency_s"] for row in rows]
    costs = [sum(row["cost_usd"] for row in group) for group in grouped]
    return {"runs": count, "calls_avg": avg(map(len, grouped)), "calls_max": max(map(len, grouped)),
            "latency_call_avg": avg(timings), "latency_call_p50": p(timings, .5), "latency_call_p95": p(timings, .95),
            "latency_game_avg": avg(elapsed), "latency_game_p95": p(elapsed, .95),
            "tokens_in_avg": avg(sum(row["input_tokens"] for row in group) for group in grouped),
            "tokens_out_avg": avg(sum(row["output_tokens"] for row in group) for group in grouped),
            "cost_game_avg": avg(costs), "cost_game_max": max(costs),
            "error_rate": sum(row["outcome"] != "ok" for row in rows) / len(rows),
            "retry_rate": sum(row["retries"] > 0 for row in rows) / len(rows)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--budget", type=float, default=5)
    opts = parser.parse_args()
    if len(str(opts.runs)) > 3 or not 1 <= opts.runs <= 100 or not opts.budget > 0:
        parser.error("Use 1–100 runs and a positive budget.")
    config = llm_settings()
    if config["LLM_PROVIDER"] == "fake":
        parser.error("Live reports require the real model in the services and this shell.")
    price_in, price_out = (float(setting(name)) for name in ("PRICE_INPUT_PER_M", "PRICE_OUTPUT_PER_M"))
    if min(price_in, price_out) <= 0 or not all(map(math.isfinite, (price_in, price_out, opts.budget))):
        parser.error("Set finite positive prices and budget.")
    print(f"Up to {(opts.runs + 1) * 43} model calls including warm-ups. Budget: ${opts.budget:.2f}.")
    if not opts.yes and input("Continue? (y/n) ").strip().lower() != "y":
        return
    date = datetime.now().strftime("%Y-%m-%d")
    token = uuid4().hex[:12]
    path = DATA / "benchmark.jsonl"
    summary = {"price_input_per_m": price_in, "price_output_per_m": price_out,
               "model": config["LLM_MODEL"], "date": date}
    lines = ["# AI Arcade cost and latency report", ""]
    all_rows, spent = [], 0

    for game, port in GAMES.items():
        durations, actions, rows = [], [], []
        base = setting(f"{game.upper()}_URL", f"http://127.0.0.1:{port}")
        with httpx.Client(base_url=base, timeout=150, trust_env=False, headers={
            "X-Arcade-Internal": setting("ARCADE_INTERNAL_SECRET"), "X-Player": "bench-" + token + "-" + game,
        }) as client:
            for number in range(opts.runs + 1):
                started = time.perf_counter()
                tag = f"{token}-{game}-{number}"
                click = full_game(client, game, tag)
                elapsed = time.perf_counter() - started
                recorded = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
                selected = [row for row in recorded if row["run"] == tag]
                if not selected:
                    raise RuntimeError("No model calls recorded. Confirm the services use the live model and share ARCADE_DATA.")
                spent += sum(row["cost_usd"] or 0 for row in selected)
                if spent >= opts.budget:
                    raise RuntimeError("Benchmark stopped after a completed run reached the budget. No final report written.")
                if number:
                    for row in selected:
                        row["run"] = str(number)
                    rows.extend(selected)
                    durations.append(elapsed)
                    actions.extend(click)
        result = stats(rows, durations, opts.runs)
        result.update(latency_action_p50=p(actions, .5), latency_action_p95=p(actions, .95))
        summary[game] = result
        all_rows.extend(rows)
        expensive = max(rows, key=lambda row: row["cost_usd"])["step"]
        lines += [f"## {game}", "", "| Measure | Value |", "| --- | --- |",
                  *[f"| {key} | {value:.6f} |" for key, value in result.items()], "",
                  f"Estimated per 100 games: ${result['cost_game_avg']*100:.4f}; per 1,000: ${result['cost_game_avg']*1000:.4f}.",
                  f"Highest-cost individual step: {expensive}.", ""]
    average = statistics.mean(summary[game]["cost_game_avg"] for game in GAMES)
    lines += ["## Arcade", "", f"{opts.runs * 3} measured games. Equal-mix mean cost: ${average:.6f} per game.",
              "Compare a second measured run after changing the model or prompt length."]
    folder = Path("reports")
    folder.mkdir(exist_ok=True)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (folder / f"cost_report_{date}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (folder / f"cost_report_{date}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)


if __name__ == "__main__":
    main()
