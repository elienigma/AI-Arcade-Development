import json
import time

from shared.arcade import is_fake
from shared.fake_model import fake_reply
from shared.recorder import CALLS, record


def main():
    if not is_fake():
        raise SystemExit("Set LLM_PROVIDER=fake to run this free check.")

    for game in ("mystery", "kitchen", "quiz"):
        started = time.time()
        reply = fake_reply(game)
        if game == "kitchen":
            assert {"title", "ingredients", "steps"} <= json.loads(reply).keys()
        elif game == "quiz":
            assert 1 <= json.loads(reply)["pick"] <= 4
        else:
            assert reply.strip()
        record(game, "foundation_check", started, 0, 0, "fake")
        print(f"PASS {game}")

    assert len(CALLS) == 3
    assert all(call["input_tokens"] == call["output_tokens"] == 0 for call in CALLS)
    print("PASS recorder. Three practice replies recorded. Zero API calls.")


if __name__ == "__main__":
    main()
