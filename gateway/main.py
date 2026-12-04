import hashlib
import re
import secrets
import smtplib
import time
import ssl
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from email.message import EmailMessage
from threading import Lock
from uuid import uuid4

import httpx
import jwt
import redis
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from email_validator import EmailNotValidError, validate_email
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError

from gateway import setup
from gateway.db import engine, metadata, resets, results, sessions, spent_refresh, users
from shared.arcade import setting
from shared.runtime import PLAYER, REQUEST_ID, event

PH = PasswordHasher()
DUMMY = PH.hash(secrets.token_urlsafe(32))
LOCK = Lock()
COUNTS = defaultdict(deque)
POOL = redis.Redis.from_url(setting("REDIS_URL")) if setting("REDIS_URL", "") else None
GAMES = {"mystery": 8301, "kitchen": 8302, "quiz": 8303}
ACTIONS = {"mystery": {"ask", "walk", "search", "consult", "accuse", "confirm"},
           "kitchen": {"cook"}, "quiz": {"answer"}}
JWT_SECRET = setting("ARCADE_JWT_SECRET")
if len(JWT_SECRET.encode()) < 32:
    raise RuntimeError("ARCADE_JWT_SECRET must be at least 32 bytes.")


@asynccontextmanager
async def lifespan(app):
    metadata.create_all(engine)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(setup.router)


@app.middleware("http")
async def privacy(request, next_call):
    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if re.fullmatch(r"[a-zA-Z0-9_-]{8,64}", incoming) else uuid4().hex
    REQUEST_ID.set(request_id)
    request.state.request_id = request_id
    try:
        response = await next_call(request)
    except Exception:
        response = JSONResponse({"detail": "The arcade could not process that request."}, status_code=503)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    event("gateway", "request", status=response.status_code, method=request.method,
          player_id=getattr(request.state, "player", ""))
    return response


@app.exception_handler(RequestValidationError)
async def validation(_, error):
    return JSONResponse({"detail": "Check the submitted fields."}, status_code=422)


def fail(code, message):
    raise HTTPException(code, message)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def limit(key, cap, seconds, *, count=True):
    now = time.time()
    retry = 0
    if POOL:
        script = """local k=KEYS[1]
        redis.call('ZREMRANGEBYSCORE',k,0,ARGV[1]-ARGV[2])
        local count=redis.call('ZCARD',k)
        if count>=tonumber(ARGV[3]) then
          local first=redis.call('ZRANGE',k,0,0,'WITHSCORES')
          return math.max(1,math.ceil(tonumber(first[2])+ARGV[2]-ARGV[1]))
        end
        if ARGV[4]=='1' then
          redis.call('ZADD',k,ARGV[1],ARGV[5])
          redis.call('EXPIRE',k,ARGV[2])
        end
        return 0"""
        retry = POOL.eval(script, 1, f"arcade:limit:{key}", now, seconds, cap, int(count), uuid4().hex)
    else:
        with LOCK:
            queue = COUNTS[key]
            while queue and queue[0] <= now - seconds:
                queue.popleft()
            if len(queue) >= cap:
                retry = max(1, int(queue[0] + seconds - now) + 1)
            elif count:
                queue.append(now)
    if retry:
        raise HTTPException(429, "Too many requests. Try again shortly.", headers={"Retry-After": str(retry)})


def identify(request, email=""):
    source = request.client.host if request.client else ""
    proof = request.headers.get("x-arcade-internal", "")
    forwarded = request.headers.get("x-arcade-ip", "")
    if forwarded and secrets.compare_digest(proof, setting("ARCADE_INTERNAL_SECRET")):
        source = forwarded
    return digest(f"{source}\n{email}")


def email_address(value):
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized.lower()
    except (AttributeError, EmailNotValidError):
        fail(422, "Enter a valid email address.")


def username(value):
    value = value.strip() if isinstance(value, str) else ""
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", value) or value.casefold() in {
        "admin", "root", "moderator", "support", "fuck", "shit"
    }:
        fail(422, "Choose an available username with 3–20 letters, numbers or underscores.")
    return value


def verify_rules(value, email, name):
    if not isinstance(value, str) or not 10 <= len(value) <= 256 or value.casefold() in {
        email, name.casefold(), "password123", "1234567890", "qwertyuiop", "letmein123"
    }:
        fail(422, "Use 10–256 characters and avoid your email, username, or common passwords.")


def verify_hash(stored, supplied):
    try:
        return PH.verify(stored, supplied if isinstance(supplied, str) and len(supplied) <= 256 else "")
    except VerifyMismatchError:
        return False


def issue(conn, response, user, sid=None):
    now = int(time.time())
    sid = sid or uuid4().hex
    refresh = secrets.token_urlsafe(32)
    fields = dict(owner=user["id"], refresh=digest(refresh), expires=now + 604800)
    if conn.execute(update(sessions).where(sessions.c.sid == sid).values(**fields)).rowcount == 0:
        conn.execute(insert(sessions).values(sid=sid, **fields))
    token = jwt.encode({"sub": user["id"], "iat": now, "exp": now + 900, "jti": uuid4().hex,
                        "sid": sid, "role": "player", "ver": user["version"]}, JWT_SECRET, algorithm="HS256")
    for name, value, age in (("arcade_access", token, 900), ("arcade_refresh", refresh, 604800)):
        response.set_cookie(name, value, max_age=age, httponly=True, samesite="strict",
                            secure=setting("SECURE_COOKIES", "1") == "1")


def player(request: Request):
    if setup.needs_setup():
        fail(428, "Set up your model key first.")
    token = request.cookies.get("arcade_access", "")
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=["HS256"],
                            options={"require": ["sub", "iat", "exp", "jti", "sid", "role", "ver"]})
    except jwt.PyJWTError:
        fail(401, "Sign in to continue.")
    with engine.connect() as conn:
        row = conn.execute(select(users).join(sessions, sessions.c.owner == users.c.id).where(
            users.c.id == claims["sub"], sessions.c.sid == claims["sid"],
            users.c.version == claims["ver"], sessions.c.expires > int(time.time())
        )).mappings().first()
    if not row:
        fail(401, "Sign in to continue.")
    request.state.player = row["id"]
    PLAYER.set(row["id"])
    return row


def profile(row):
    return {"username": row["username"], "game_id": row["id"]}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register", status_code=201)
def register(body: dict, request: Request):
    if setup.needs_setup():
        fail(428, "Set up your model key first.")
    limit("register:" + identify(request), 10, 3600)
    email, name, password = email_address(body.get("email")), username(body.get("username")), body.get("password")
    verify_rules(password, email, name)
    if password != body.get("password_again"):
        fail(422, "Passwords must match.")
    row = {"id": uuid4().hex, "email": email, "username": name, "username_key": name.casefold(),
           "password_hash": PH.hash(password), "version": 0}
    try:
        with engine.begin() as conn:
            conn.execute(insert(users).values(**row))
    except IntegrityError:
        fail(409, "Choose a different email or username.")
    return profile(row)


@app.post("/api/auth/login")
def login(body: dict, request: Request, response: Response):
    if setup.needs_setup():
        fail(428, "Set up your model key first.")
    email = str(body.get("email", "")).strip().casefold()[:254]
    key = "login:" + identify(request, email)
    limit(key, 5, 900, count=False)
    with engine.begin() as conn:
        row = conn.execute(select(users).where(users.c.email == email)).mappings().first()
        if not verify_hash(row["password_hash"] if row else DUMMY, body.get("password")) or not row:
            limit(key, 5, 900)
            fail(401, "Email or password is wrong.")
        issue(conn, response, row)
    return profile(row)


@app.post("/api/auth/refresh")
def refresh(request: Request, response: Response):
    token = digest(request.cookies.get("arcade_refresh", ""))
    with engine.begin() as conn:
        found = conn.execute(select(sessions).where(sessions.c.refresh == token,
                                                    sessions.c.expires > int(time.time()))).mappings().first()
        if found and conn.execute(delete(sessions).where(sessions.c.refresh == token)).rowcount == 1:
            conn.execute(insert(spent_refresh).values(refresh=token, sid=found["sid"], expires=found["expires"]))
            conn.execute(delete(spent_refresh).where(spent_refresh.c.expires <= int(time.time())))
            row = conn.execute(select(users).where(users.c.id == found["owner"])).mappings().one()
            issue(conn, response, row, found["sid"])
            return profile(row)
        replay = conn.execute(select(spent_refresh.c.sid).where(
            spent_refresh.c.refresh == token, spent_refresh.c.expires > int(time.time())
        )).scalar_one_or_none()
        if replay:
            conn.execute(delete(sessions).where(sessions.c.sid == replay))
    fail(401, "Sign in to continue.")


def clear(response):
    for cookie in ("arcade_access", "arcade_refresh"):
        response.delete_cookie(cookie, httponly=True, samesite="strict",
                               secure=setting("SECURE_COOKIES", "1") == "1")


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    with engine.begin() as conn:
        conn.execute(delete(sessions).where(sessions.c.refresh == digest(request.cookies.get("arcade_refresh", ""))))
    clear(response)
    return {"ok": True}


@app.post("/api/auth/logout-all")
def logout_all(response: Response, row=Depends(player)):
    with engine.begin() as conn:
        conn.execute(delete(sessions).where(sessions.c.owner == row["id"]))
    clear(response)
    return {"ok": True}


@app.get("/api/me")
def me(row=Depends(player)):
    return profile(row)


def send_reset(email, token):
    host = setting("SMTP_HOST", "")
    if not host:
        return
    message = EmailMessage()
    message["From"], message["To"] = setting("SMTP_FROM", "arcade@example.test"), email
    message["Subject"] = "AI Arcade password reset"
    message.set_content(f"Open {setting('WEB_URL', 'http://localhost:3100')}/reset and enter this one-time code: {token}\nExpires in 30 minutes.")
    try:
        password = setting("SMTP_PASSWORD", "")
        if password:
            with smtplib.SMTP_SSL(host, 465, timeout=8, context=ssl.create_default_context()) as smtp:
                smtp.login(setting("SMTP_FROM"), password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, int(setting("SMTP_PORT", "1025")), timeout=8) as smtp:
                smtp.send_message(message)
    except OSError:
        event("gateway", "reset_mail_failed")


@app.post("/api/auth/forgot")
def forgot(body: dict, request: Request, tasks: BackgroundTasks):
    email = str(body.get("email", "")).strip().casefold()[:254]
    limit("forgot:" + identify(request, email), 3, 3600)
    if setting("SMTP_HOST", ""):
        with engine.begin() as conn:
            row = conn.execute(select(users.c.id).where(users.c.email == email)).first()
            if row:
                token = secrets.token_urlsafe(32)
                conn.execute(insert(resets).values(digest=digest(token), owner=row.id,
                                                   expires=int(time.time()) + 1800))
                tasks.add_task(send_reset, email, token)
    return {"message": "If that email has an account, a link is on its way.",
            "enabled": bool(setting("SMTP_HOST", ""))}


@app.post("/api/auth/reset")
def reset(body: dict):
    token, password = str(body.get("token", ""))[:128], body.get("password")
    with engine.begin() as conn:
        target = conn.execute(select(resets).where(resets.c.digest == digest(token),
                                                    resets.c.expires > int(time.time()))).mappings().first()
        if not target:
            fail(400, "The reset code is invalid or expired.")
        row = conn.execute(select(users).where(users.c.id == target["owner"])).mappings().one()
        verify_rules(password, row["email"], row["username"])
        if conn.execute(delete(resets).where(resets.c.digest == digest(token))).rowcount != 1:
            fail(400, "The reset code is invalid or expired.")
        conn.execute(update(users).where(users.c.id == row["id"]).values(
            password_hash=PH.hash(password), version=users.c.version + 1))
        conn.execute(delete(sessions).where(sessions.c.owner == row["id"]))
        conn.execute(delete(resets).where(resets.c.owner == row["id"]))
    return {"ok": True}


@app.post("/api/account/{action}")
def account(action: str, body: dict, response: Response, row=Depends(player)):
    if action not in {"username", "password", "delete"}:
        fail(404, "Unknown account action.")
    if not verify_hash(row["password_hash"], body.get("current_password")):
        fail(401, "Current password is wrong.")
    try:
        with engine.begin() as conn:
            if action == "username":
                name = username(body.get("username"))
                conn.execute(update(users).where(users.c.id == row["id"]).values(username=name, username_key=name.casefold()))
            elif action == "password":
                verify_rules(body.get("password"), row["email"], row["username"])
                conn.execute(update(users).where(users.c.id == row["id"]).values(
                    password_hash=PH.hash(body["password"]), version=users.c.version + 1))
                conn.execute(delete(sessions).where(sessions.c.owner == row["id"]))
                clear(response)
            else:
                conn.execute(delete(users).where(users.c.id == row["id"]))
                clear(response)
    except IntegrityError:
        fail(409, "Choose a different username.")
    return {"ok": True}


def board(game, viewer):
    with engine.connect() as conn:
        rows = conn.execute(select(results, users.c.username).join(users).where(results.c.game == game)).mappings()
        totals = {}
        for row in rows:
            info = totals.setdefault(row["owner"], {"game_id": row["owner"], "username": row["username"],
                                                     "points": 0, "used": 0, "games": 0})
            info["points"] += row["points"]
            info["used"] += row["used"] if game != "mystery" or row["points"] else 0
            info["games"] += 1
    ordered = sorted(totals.values(), key=lambda row: (-row["points"], -row["games"] if game == "quiz" else row["used"], row["username"].casefold()))
    public = [{"rank": index, **{key: item[key] for key in ("game_id", "username", "points")}}
              for index, item in enumerate(ordered, 1)]
    return {"top": public[:10], "mine": next((item for item in public if item["game_id"] == viewer), None)}


@app.get("/api/leaderboard/{game}")
def leaderboard(game: str, row=Depends(player)):
    if game not in GAMES:
        fail(404, "Unknown game.")
    limit("board:" + row["id"], 60, 60)
    return board(game, row["id"])


def forward(game, suffix, request, row, payload=None):
    if game not in GAMES:
        fail(404, "Unknown game.")
    limit("game:" + row["id"], 30, 60)
    if request.method == "POST":
        limit("daily-model-actions:" + row["id"], 120, 86400)
    url = setting(f"{game.upper()}_URL", f"http://127.0.0.1:{GAMES[game]}") + suffix
    headers = {"X-Arcade-Internal": setting("ARCADE_INTERNAL_SECRET"), "X-Player": row["id"],
               "X-Request-ID": request.state.request_id}
    if game == "mystery" and suffix.endswith("/ask") and "application/x-ndjson" in request.headers.get("accept", ""):
        headers["Accept"] = "application/x-ndjson"
        stream_client = httpx.Client(timeout=35, trust_env=False)
        try:
            stream_request = stream_client.build_request("POST", url, json=payload, headers=headers)
            opened = stream_client.send(stream_request, stream=True)
            opened.raise_for_status()
        except httpx.HTTPError:
            stream_client.close()
            fail(503, "The interrogation is unavailable. Try again.")

        def relay():
            try:
                yield from opened.iter_bytes()
            finally:
                opened.close()
                stream_client.close()

        return StreamingResponse(relay(), media_type="application/x-ndjson")
    try:
        remote = httpx.request(request.method, url, json=payload, timeout=135, trust_env=False, headers={
            "X-Arcade-Internal": setting("ARCADE_INTERNAL_SECRET"), "X-Player": row["id"],
            "X-Request-ID": request.state.request_id})
    except httpx.HTTPError:
        fail(503, "The game service is slow or unavailable. Try again.")
    if remote.status_code >= 500:
        fail(503, "The game service could not finish that step. Try again.")
    data = remote.json()
    if not remote.is_success:
        fail(remote.status_code, data.get("detail", "The game rejected the request."))
    result = data.pop("result", None)
    if result:
        try:
            with engine.begin() as conn:
                conn.execute(insert(results).values(game=game, game_id=data["id"], owner=row["id"], **result))
        except IntegrityError:
            pass
    return data


@app.post("/api/games/{game}/games")
def new_game(game: str, request: Request, payload: dict, row=Depends(player)):
    limit("new:" + row["id"], 10, 3600)
    return forward(game, "/games", request, row, payload)


@app.get("/api/games/{game}/games/{game_id}")
def read_game(game: str, game_id: str, request: Request, row=Depends(player)):
    if not re.fullmatch(r"[a-f0-9]{32}", game_id):
        fail(404, "Game not found.")
    return forward(game, f"/games/{game_id}", request, row)


@app.post("/api/games/{game}/games/{game_id}/{action}")
def act(game: str, game_id: str, action: str, request: Request, payload: dict, row=Depends(player)):
    if action not in ACTIONS.get(game, ()) or not re.fullmatch(r"[a-f0-9]{32}", game_id):
        fail(404, "Unknown game action.")
    return forward(game, f"/games/{game_id}/{action}", request, row, payload)
