import time

CALLS = []


def record(game, step, started, input_tokens, output_tokens, model, outcome="ok", retries=0):
    ended = time.time()
    CALLS.append({
        "game": game,
        "step": step,
        "started": started,
        "ended": ended,
        "seconds": ended - started,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "model": model,
        "outcome": outcome,
        "retries": retries,
    })
