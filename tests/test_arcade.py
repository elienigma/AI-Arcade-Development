import time

from fastapi.testclient import TestClient
from sqlalchemy import select

from gateway.db import engine, users
from gateway.main import app as gateway
from kitchen.main import app as kitchen, clashes
from mystery.main import app as mystery, graph
from quiz.main import app as quiz

HEADERS = {"X-Arcade-Internal": "test-only-internal-key", "X-Player": "test-player"}
CREDS = {"email": "student@example.com", "username": "Detective", "password": "local-test-password",
         "password_again": "local-test-password"}


def test_accounts_and_rate_limit():
    with TestClient(gateway) as client:
        assert client.post("/api/games/mystery/games", json={}).status_code == 401
        assert client.post("/api/auth/register", json={**CREDS, "password": "short"}).status_code == 422
        assert client.post("/api/auth/register", json=CREDS).status_code == 201
        with engine.connect() as conn:
            saved = conn.execute(select(users.c.password_hash)).scalar_one()
            assert saved.startswith("$argon2") and CREDS["password"] not in saved
        assert client.post("/api/auth/register", json={**CREDS, "email": CREDS["email"].upper(),
                                                        "username": "Different"}).status_code == 409
        errors = [client.post("/api/auth/login", json={"email": email, "password": "wrong"}).json()
                  for email in (CREDS["email"], "missing@example.com")]
        assert errors[0] == errors[1]
        for _ in range(4):
            assert client.post("/api/auth/login", json={**CREDS, "password": "wrong"}).status_code == 401
        refused = client.post("/api/auth/login", json={**CREDS, "password": "wrong"})
        assert refused.status_code == 429 and int(refused.headers["Retry-After"]) > 0
        assert client.post("/api/auth/login", json={**CREDS, "email": CREDS["email"].upper(),
            "password": CREDS["password"]}).status_code == 429  # Same identity ignoring case.


def test_session_refresh_and_revoke():
    with TestClient(gateway) as client:
        credentials = {**CREDS, "email": "second@example.com", "username": "Second"}
        assert client.post("/api/auth/register", json=credentials).status_code == 201
        res = client.post("/api/auth/login", json=credentials)
        assert res.status_code == 200
        assert "httponly" in res.headers["set-cookie"].casefold()
        old = client.cookies.get("arcade_refresh")
        assert client.post("/api/auth/refresh").status_code == 200
        assert old != client.cookies.get("arcade_refresh")
        assert client.get("/api/me").json()["username"] == "Second"
        assert client.post("/api/auth/logout-all").status_code == 200
        assert client.get("/api/me").status_code == 401


def test_mystery_pause_survives_checkpoint_reload(monkeypatch):
    from mystery import main
    with TestClient(mystery, headers=HEADERS) as client:
        assert client.post("/games", headers={"X-Arcade-Internal": ""}).status_code == 403
        state = client.post("/games").json()
        url = f"/games/{state['id']}"
        assert client.get(url, headers={"X-Player": "different"}).status_code == 404
        clue = client.post(url + "/search", json={}).json()
        assert len(clue["clues"]) == 1
        pending = client.post(url + "/accuse", json={"suspect": "mara", "weapon": "brass seal"}).json()
        assert pending["pending"] and pending["status"] == "playing"
        monkeypatch.setattr(main, "engine", graph())
        assert client.get(url).json()["pending"]
        verdict = client.post(url + "/confirm", json={"confirm": True}).json()
        assert verdict["status"] == "won"


def test_kitchen_and_alias_check():
    assert clashes("Groundnuts", ["peanut"]) == ["peanut"]
    with TestClient(kitchen, headers=HEADERS) as client:
        url = f"/games/{client.post('/games').json()['id']}"
        assert client.post(url + "/cook", json={"ingredients": ["milk", "rice"],
                                               "allergies": ["dairy"]}).status_code == 200
        for _ in range(80):
            view = client.get(url).json()
            if view["status"] != "running":
                break
            time.sleep(.15)
        assert view["status"] == "served", view
        assert view["recipe"]["ingredients"] == ["rice"]


def test_quiz_public_view_and_duplicate_round():
    with TestClient(quiz, headers=HEADERS) as client:
        state = client.post("/games", json={"topic": "science"}).json()
        assert "key" not in state and "panel" not in state
        url = f"/games/{state['id']}/answer"
        for round_no, answer in enumerate((1, 0, 2, 1, 3), 1):
            state = client.post(url, json={"round": round_no, "pick": answer}).json()
            assert state["scores"]["player"] == round_no
            assert client.post(url, json={"round": round_no, "pick": answer}).status_code == 409
        assert state["status"] == "finished"


def test_mystery_stream_returns_words_then_saved_state():
    import json
    with TestClient(mystery, headers=HEADERS) as client:
        created = client.post("/games").json()
        response = client.post(f"/games/{created['id']}/ask",
                               headers={"Accept": "application/x-ndjson"},
                               json={"suspect": "iris", "question": "What did you hear?"})
        events = [json.loads(line) for line in response.text.splitlines()]
        assert response.status_code == 200
        assert any(event.get("delta") for event in events[:-1])
        assert events[-1]["state"]["questions_left"] == 9
        assert client.get(f"/games/{created['id']}").json() == events[-1]["state"]
