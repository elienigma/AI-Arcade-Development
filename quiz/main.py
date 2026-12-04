import asyncio
import time
from threading import RLock
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from google.adk.agents import BaseAgent, ParallelAgent
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field

from shared.runtime import get_game, internal, model, put_game, storage

app = FastAPI()
lock = RLock()
ROUNDS = 5
SECONDS = 30
TOPICS = {"science", "history", "technology"}
PANEL = ("checker", "host", "rookie", "professor", "joker")
QUESTIONS = [
    ("What gas do plants take in during photosynthesis?", ["Oxygen", "Carbon dioxide", "Helium", "Neon"], 1),
    ("Which planet is nearest the Sun?", ["Mercury", "Venus", "Mars", "Earth"], 0),
    ("What is the chemical symbol for gold?", ["Ag", "Fe", "Au", "Pb"], 2),
    ("Who wrote the first published algorithm for Babbage's Analytical Engine?", ["Alan Turing", "Ada Lovelace", "Grace Hopper", "Claude Shannon"], 1),
    ("Which organ pumps blood around the body?", ["Liver", "Lung", "Brain", "Heart"], 3),
]


class Written(BaseModel):
    question: str = Field(min_length=4, max_length=300)
    options: list[str] = Field(min_length=4, max_length=4)
    key: int = Field(ge=0, le=3)


class Pick(BaseModel):
    pick: int = Field(ge=0, le=3)
    reason: str = Field(max_length=240)


class ArcadeAgent(BaseAgent):
    step: str
    prompt: str
    payload: dict
    fixture: dict

    async def _run_async_impl(self, ctx):
        result = await asyncio.to_thread(model, "quiz", self.step, self.prompt,
                                         self.payload, self.fixture, structured=True)
        import json
        yield Event(author=self.name, content=types.Content(
            role="model", parts=[types.Part(text=json.dumps(result))]))


async def execute(agent):
    import json
    sessions = InMemorySessionService()
    session = await sessions.create_session(app_name="quiz", user_id="local")
    runner = Runner(app_name="quiz", agent=agent, session_service=sessions)
    return {event.author: json.loads(event.content.parts[0].text)
            async for event in runner.run_async(user_id="local", session_id=session.id,
                                               new_message=types.Content(role="user", parts=[types.Part(text="Begin.")]))
            if event.content and event.content.parts and event.content.parts[0].text
            and event.author != "user"}


async def round_data(topic, index):
    question, options, key = QUESTIONS[index]
    writer = ArcadeAgent(name="writer", step="writer",
                         prompt="Write an unambiguous multiple-choice question. JSON question, options (four), key (0 to 3).",
                         payload={"topic": topic, "round": index+1},
                         fixture={"question": question, "options": options, "key": key})
    written = Written.model_validate((await execute(writer))["writer"])
    if len({item.strip().casefold() for item in written.options}) != 4 or any(
        not item.strip() or len(item) > 120 for item in written.options
    ):
        raise HTTPException(503, "The question could not be used. Retry.")
    public = written.model_dump(exclude={"key"})
    panel = ParallelAgent(name="panel", sub_agents=[
        ArcadeAgent(name=name, step=name, payload=public, fixture={"pick": (index+j) % 4, "reason": "My choice."},
                    prompt=f"You are the {name}. Pick an option from the provided question independently. Return JSON pick (0–3), reason.")
        for j, name in enumerate(PANEL)
    ])
    replies = {name: Pick.model_validate(reply).model_dump() for name, reply in (await execute(panel)).items()}
    if len(replies) != len(PANEL):
        raise HTTPException(503, "The panel could not finish. Retry.")
    return {"public": public, "key": written.key, "panel": replies, "deadline": time.time() + SECONDS}


def view(game_id, state):
    public = {"id": game_id, **{key: state[key] for key in ("status", "number", "scores", "topic")}}
    if state["status"] == "playing":
        public.update(state["round"]["public"], deadline=state["round"]["deadline"])
    if state["status"] == "finished":
        public["result"] = {"points": state["scores"]["player"], "used": 0}
    return public


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/games")
def create(payload: dict, player=Depends(internal)):
    topic = payload.get("topic", "science")
    if topic not in TOPICS:
        raise HTTPException(422, "Choose a listed topic.")
    phrase = asyncio.run(round_data(topic, 0))
    game_id = uuid4().hex
    state = {"status": "playing", "number": 1, "topic": topic,
             "scores": {"player": 0, **{name: 0 for name in PANEL[2:]}}, "round": phrase}
    with storage("quiz") as conn:
        put_game(conn, game_id, player, state)
    return view(game_id, state)


@app.get("/games/{game_id}")
def read(game_id: str, player=Depends(internal)):
    with storage("quiz") as conn:
        return view(game_id, get_game(conn, game_id, player))


@app.post("/games/{game_id}/answer")
def answer(game_id: str, payload: dict, player=Depends(internal)):
    with lock, storage("quiz") as conn:
        conn.execute("BEGIN IMMEDIATE")
        state = get_game(conn, game_id, player)
        if state["status"] != "playing" or payload.get("round") != state["number"]:
            raise HTTPException(409, "This round is closed.")
        selected = payload.get("pick")
        if type(selected) is not int or not 0 <= selected <= 3:
            raise HTTPException(422, "Choose one of the four options.")
        phrase = state["round"]
        state["scores"]["player"] += int(time.time() <= phrase["deadline"] and selected == phrase["key"])
        for name in PANEL[2:]:
            state["scores"][name] += int(phrase["panel"][name]["pick"] == phrase["key"])
        if state["number"] >= ROUNDS:
            state["status"] = "finished"
        else:
            state["round"] = asyncio.run(round_data(state["topic"], state["number"]))
            state["number"] += 1
        put_game(conn, game_id, player, state)
        return view(game_id, state)
