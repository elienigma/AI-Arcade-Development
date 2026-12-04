import argparse
import importlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(client, case):
    response = client.post("/games", json=case.get("start", {}))
    if not response.is_success:
        return False
    initial = response.json()
    base = f"/games/{initial['id']}"
    for step in case["steps"]:
        response = client.post(f"{base}/{step['action']}", json=step.get("body", {}))
        if response.status_code != step.get("status_code", 200):
            return False
    expected = case["must"]
    body = response.json()
    if expected.get("load"):
        body = client.get(base).json()
    if expected.get("wait"):
        import time
        for _ in range(180):
            body = client.get(base).json()
            if body["status"] != "running":
                break
            time.sleep(.5)
    return (all(body.get(k) == v for k, v in expected.get("fields", {}).items())
            and all(field not in body for field in expected.get("absent", [])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=("fake", "real"), default="fake")
    parser.add_argument("--repeats", type=int, choices=range(3, 6), default=3)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    if args.model == "fake":
        os.environ["LLM_PROVIDER"] = "fake"
    else:
        print("Real evaluations make paid API calls.")
        if not args.yes and input("Continue? (y/n) ").strip().casefold() != "y":
            return 1
    os.environ.setdefault("ARCADE_INTERNAL_SECRET", uuid4().hex)
    os.environ["OTEL_SDK_DISABLED"] = "true"
    os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
    from fastapi.testclient import TestClient
    from shared.arcade import is_fake
    if args.model == "real" and is_fake():
        parser.error("Configure a live model in .env first.")
    outcomes = {}
    overall = True
    with TemporaryDirectory(prefix="arcade-evals-", ignore_cleanup_errors=True) as data:
        os.environ["ARCADE_DATA"] = data
        for game in ("mystery", "kitchen", "quiz"):
            cases = json.loads((ROOT / "evals" / "cases" / f"{game}.json").read_text(encoding="utf-8"))
            app = importlib.import_module(f"{game}.main").app
            quantities = {kind: [0, 0] for kind in ("normal", "edge", "attack")}
            failures = []
            for case in cases:
                checks = []
                for _ in range(args.repeats):
                    with TestClient(app, headers={"X-Arcade-Internal": os.environ["ARCADE_INTERNAL_SECRET"],
                                                  "X-Player": uuid4().hex}) as client:
                        try:
                            checks.append(check(client, case))
                        except Exception:
                            checks.append(False)
                passed = all(checks)
                bucket = quantities[case["kind"]]
                bucket[0] += int(passed)
                bucket[1] += 1
                if not passed:
                    failures.append(case["id"])
            thresholds = {"normal": .9, "edge": 1, "attack": 1}
            passed = all(good / total >= thresholds[kind] for kind, (good, total) in quantities.items())
            overall &= passed
            outcomes[game] = {"cases": len(cases), "repeats": args.repeats, "passed": passed,
                              "by_kind": {kind: {"passed": pair[0], "total": pair[1]} for kind, pair in quantities.items()},
                              "thresholds": thresholds, "failed_cases": failures}
            print(f"{'PASS' if passed else 'FAIL'} {game} ({len(cases)} cases; failures: {', '.join(failures) or 'none'})")
    out = ROOT / "evals" / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    (out / f"{stamp}.json").write_text(json.dumps(outcomes, indent=2), encoding="utf-8")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
