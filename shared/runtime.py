import hmac
import json
import logging
import os
import sqlite3
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, Request
from openai import OpenAI

from shared.arcade import llm_settings, setting

DATA = Path(setting("ARCADE_DATA", "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
REQUEST_ID = ContextVar("request_id", default="")
PLAYER = ContextVar("player", default="")
RUN = ContextVar("benchmark_run", default="")
MODEL_DELTA = ContextVar("model_delta", default=None)


def event(service, name, **fields):
    row = {"time": datetime.now(timezone.utc).isoformat(), "service": service, "level": "INFO",
           "event": name, "request_id": REQUEST_ID.get(), "player_id": PLAYER.get(), **fields}
    print(json.dumps(row), flush=True)


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def spend_tokens(delta, day, player):
    if not player:
        return
    with sqlite3.connect(DATA / "spend.sqlite3", timeout=10) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT, player TEXT, tokens INTEGER, PRIMARY KEY(day, player))")
        previous = conn.execute("SELECT tokens FROM usage WHERE day=? AND player=?", (day, player)).fetchone()
        total = (previous[0] if previous else 0) + delta
        if delta > 0 and total > int(setting("DAILY_TOKEN_CAP", "50000")):
            raise HTTPException(429, "Daily model token limit reached.")
        conn.execute("INSERT INTO usage VALUES (?, ?, ?) ON CONFLICT(day, player) DO UPDATE SET tokens=excluded.tokens",
                     (day, player, max(0, total)))


def model(game, step, prompt, payload, fake, *, structured=False, response_schema=None):
    config = llm_settings()
    if config["LLM_PROVIDER"] == "fake":
        send = MODEL_DELTA.get()
        if game == "mystery" and send:
            for word in fake.split(" "):
                send(word + " ")
        return fake
    day = datetime.now(timezone.utc).date().isoformat()
    player = PLAYER.get()
    completion_limit = 1000 if game == "kitchen" and step == "cook" else 500
    held = len(prompt.encode("utf-8")) + len(json.dumps(payload).encode("utf-8")) + completion_limit + 200
    spend_tokens(held, day, player)
    started = time.time()
    outcome = "error"
    tokens_in = tokens_out = None
    try:
        if config["LLM_PROVIDER"] != "openai":
            raise RuntimeError("Use fake or an OpenAI-compatible endpoint.")
        if game == "mystery":
            from langchain_openai import ChatOpenAI
            chat = ChatOpenAI(model=config["LLM_MODEL"], api_key=config["LLM_API_KEY"],
                              base_url=config["LLM_BASE_URL"] or None, timeout=18,
                              max_retries=0, max_tokens=500, stream_usage=True)
            messages = [("system", prompt), ("human", json.dumps(payload))]
            send = MODEL_DELTA.get()
            if send:
                reply = None
                for chunk in chat.stream(messages):
                    if chunk.text:
                        send(chunk.text)
                    reply = chunk if reply is None else reply + chunk
                if reply is None:
                    raise ValueError("Empty reply")
            else:
                reply = chat.invoke(messages)
            usage = reply.usage_metadata or {}
            tokens_in, tokens_out = usage.get("input_tokens"), usage.get("output_tokens")
            if not reply.text.strip():
                raise ValueError("Empty reply")
            outcome = "ok"
            return reply.text.strip()
        options = {"response_format": {"type": "json_object"}} if structured else {}
        if response_schema is not None:
            options["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "kitchen_verdict", "strict": True, "schema": response_schema},
            }
        with OpenAI(api_key=config["LLM_API_KEY"], base_url=config["LLM_BASE_URL"] or None,
                    timeout=18, max_retries=0) as client:
            response = client.chat.completions.create(
                model=config["LLM_MODEL"], max_completion_tokens=completion_limit,
                messages=[{"role": "system", "content": prompt},
                          {"role": "user", "content": json.dumps(payload)}], **options)
        usage = response.usage
        if usage:
            tokens_in, tokens_out = usage.prompt_tokens, usage.completion_tokens
        choice = response.choices[0]
        if game == "kitchen" and choice.finish_reason == "length":
            raise HTTPException(503, "The model reply reached its output limit.")
        result = choice.message.content or ""
        result = json.loads(result) if structured else result.strip()
        if not result:
            raise ValueError("Empty reply")
        outcome = "ok"
        return result
    except HTTPException:
        raise
    except Exception as error:
        if game == "kitchen":
            status = getattr(error, "status_code", None)
            if status in {401, 403}:
                raise HTTPException(503, "The provider rejected the API key or model access.") from None
            if status == 429:
                raise HTTPException(503, "The provider reported a rate or account quota limit.") from None
            if isinstance(error, json.JSONDecodeError):
                raise HTTPException(503, "The model did not return valid JSON.") from None
            if type(error).__name__ == "APITimeoutError":
                raise HTTPException(503, "The model request timed out.") from None
        raise HTTPException(503, "The model request failed.") from None
    finally:
        end = time.time()
        if tokens_in is not None and tokens_out is not None:
            refund = min(0, tokens_in + tokens_out - held)
            spend_tokens(refund, day, player)
        cost = None if tokens_in is None or tokens_out is None else (
            tokens_in * float(setting("PRICE_INPUT_PER_M", "0")) +
            tokens_out * float(setting("PRICE_OUTPUT_PER_M", "0"))) / 1_000_000
        row = {"game": game, "run": RUN.get(), "step": step, "started_at": stamp(started),
               "ended_at": stamp(end), "latency_s": round(end - started, 6), "input_tokens": tokens_in,
               "output_tokens": tokens_out, "cost_usd": cost, "outcome": outcome, "retries": 0,
               "model": config["LLM_MODEL"]}
        event(game, "model_call", **row)
        if RUN.get():
            with (DATA / "benchmark.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")


async def internal(request: Request):
    secret = setting("ARCADE_INTERNAL_SECRET")
    if not hmac.compare_digest(request.headers.get("x-arcade-internal", ""), secret):
        raise HTTPException(403, "Internal service.")
    player = request.headers.get("x-player", "")
    if not player:
        raise HTTPException(403, "Player identity required.")
    PLAYER.set(player)
    REQUEST_ID.set(request.headers.get("x-request-id", "")[:80])
    RUN.set(request.headers.get("x-benchmark-run", "")[:40])
    return player


@contextmanager
def storage(game):
    conn = sqlite3.connect(DATA / f"{game}.sqlite3", timeout=15)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, owner TEXT, state TEXT)")
        conn.commit()
        with conn:
            yield conn
    finally:
        conn.close()


def get_game(conn, game_id, player):
    row = conn.execute("SELECT state FROM games WHERE id=? AND owner=?", (game_id, player)).fetchone()
    if row is None:
        raise HTTPException(404, "Game not found.")
    return json.loads(row[0])


def put_game(conn, game_id, player, state):
    conn.execute("INSERT INTO games VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET state=excluded.state",
                 (game_id, player, json.dumps(state)))
