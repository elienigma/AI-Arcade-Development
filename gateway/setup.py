import json
import os
import secrets
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, HTTPException, Request
from openai import OpenAI
from pydantic import BaseModel, Field

from shared.arcade import setting

router = APIRouter(prefix="/api/setup")
TICKETS = {}


class KeyRequest(BaseModel):
    key: str = Field(min_length=12, max_length=512, repr=False)
    model: str = Field(default="gpt-4o-mini", min_length=1, max_length=100)


class SaveRequest(BaseModel):
    ticket: str = Field(min_length=30, max_length=100, repr=False)
    email: str = Field(default="", max_length=254)
    app_password: str = Field(default="", max_length=256, repr=False)


def screen_available(request):
    if not setting("ARCADE_PLAYER_SETTINGS", "") or not request.client or request.client.host != "127.0.0.1":
        raise HTTPException(404, "Unavailable.")
    if request.method == "POST":
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if origin != f"http://{host}" or host.split(":")[0] not in {"127.0.0.1", "localhost"}:
            raise HTTPException(403, "Use the local Arcade setup page.")


def needs_setup():
    return bool(setting("ARCADE_PLAYER_SETTINGS", "") and not setting("LLM_API_KEY", ""))


@router.get("/status")
def status(request: Request):
    screen_available(request)
    key = setting("LLM_API_KEY", "")
    return {"required": needs_setup(), "key_end": key[-4:] if key else ""}


@router.post("/test")
def test(data: KeyRequest, request: Request):
    screen_available(request)
    for ticket, record in list(TICKETS.items()):
        if record[0] < time.monotonic():
            TICKETS.pop(ticket, None)
    if len(TICKETS) >= 10:
        raise HTTPException(429, "Finish or wait for the current key tests.")
    try:
        with OpenAI(api_key=data.key, base_url="https://api.openai.com/v1", timeout=12, max_retries=0) as client:
            client.chat.completions.create(model=data.model, max_completion_tokens=16,
                                         messages=[{"role": "user", "content": "Reply OK."}])
    except Exception:
        raise HTTPException(400, "The model provider could not validate this key and model.") from None
    ticket = secrets.token_urlsafe(32)
    TICKETS[ticket] = (time.monotonic() + 300, data.key, data.model)
    return {"ticket": ticket}


@router.post("/save")
def save(data: SaveRequest, request: Request):
    screen_available(request)
    ticket = TICKETS.pop(data.ticket, None)
    if not ticket or ticket[0] < time.monotonic():
        raise HTTPException(400, "Test the key before saving.")
    config = {"LLM_PROVIDER": "openai", "LLM_API_KEY": ticket[1], "LLM_MODEL": ticket[2]}
    if data.email or data.app_password:
        if not data.app_password or not data.email.lower().endswith("@gmail.com") or any(
            char.isspace() for char in data.email
        ):
            raise HTTPException(422, "Enter a Gmail address and app password, or skip email.")
        config.update(SMTP_HOST="smtp.gmail.com", SMTP_PORT="465", SMTP_FROM=data.email,
                      SMTP_PASSWORD=data.app_password)
    path = Path(setting("ARCADE_PLAYER_SETTINGS"))
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        name = output.name
        try:
            json.dump(config, output)
            output.close()
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)
    return {"ok": True}
