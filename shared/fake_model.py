import json

FAKE_ANSWERS = {
    "mystery": "I heard the library clock strike nine while I was in the hallway.",
    "kitchen": json.dumps({
        "title": "Tomato Rice Bowl",
        "ingredients": ["1 cup cooked rice", "1 chopped tomato"],
        "steps": ["Warm the rice.", "Stir in the tomato and serve."],
    }),
    "quiz": json.dumps({"pick": 1, "reason": "I chose the first option."}),
}


def fake_reply(game):
    return FAKE_ANSWERS[game]
