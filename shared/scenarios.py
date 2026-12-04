import time
from uuid import uuid4

GAMES = {"mystery": 8301, "kitchen": 8302, "quiz": 8303}
QUESTIONS = (
    {"suspect": "mara", "question": "Where did you work tonight?"},
    {"suspect": "rowan", "question": "When did you disable the library chime?"},
    {"suspect": "iris", "question": "What was Elias working on?"},
)


def full_game(client, game, run):
    headers = {"X-Benchmark-Run": run, "X-Request-ID": uuid4().hex, "X-Player": "bench-" + run}
    durations = []

    def call(method, path, payload=None):
        start = time.perf_counter()
        response = client.request(method, path, json=payload, headers=headers)
        durations.append(time.perf_counter() - start)
        response.raise_for_status()
        return response.json()

    state = call("POST", "/games", {"topic": "science"} if game == "quiz" else {})
    path = f"/games/{state['id']}"
    if game == "mystery":
        for question in QUESTIONS:
            call("POST", path + "/ask", question)
        call("POST", path + "/search", {})
        call("POST", path + "/consult", {"query": "key"})
        call("POST", path + "/accuse", {"suspect": "mara", "weapon": "brass seal"})
        state = call("POST", path + "/confirm", {"confirm": True})
    elif game == "kitchen":
        state = call("POST", path + "/cook",
                     {"ingredients": ["rice", "tomato", "onion", "potato", "carrot"], "allergies": []})
        started = time.monotonic()
        while state["status"] == "running" and time.monotonic() - started < 210:
            time.sleep(.3)
            state = call("GET", path)
    else:
        for pick in (1, 0, 2, 1, 3):
            state = call("POST", path + "/answer", {"round": state["number"], "pick": pick})
    if state["status"] not in {"won", "served", "refused", "finished"}:
        detail = state.get("message")
        reason = f" {detail}" if isinstance(detail, str) and detail else ""
        raise RuntimeError(f"{game} stopped in {state['status']}.{reason}")
    return durations
