import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DEFAULTS = {
    "LLM_PROVIDER": "fake",
    "LLM_MODEL": "fake",
    "LLM_API_KEY": "",
    "LLM_BASE_URL": "",
}


def setting(name, default=None):
    value = os.getenv(name, "").strip()
    if value:
        return value
    location = os.getenv("ARCADE_PLAYER_SETTINGS")
    if location:
        path = Path(location)
        if path.is_file():
            value = json.loads(path.read_text(encoding="utf-8")).get(name, "").strip()
            if value:
                return value
    if default is None:
        raise RuntimeError(f"{name} is not set. Add it to .env.")
    return default


def llm_settings():
    values = {name: setting(name, default) for name, default in DEFAULTS.items()}
    values["LLM_PROVIDER"] = values["LLM_PROVIDER"].lower()
    if values["LLM_PROVIDER"] != "fake":
        values["LLM_API_KEY"] = setting("LLM_API_KEY")
        values["LLM_MODEL"] = setting("LLM_MODEL")
    return values


def is_fake():
    return llm_settings()["LLM_PROVIDER"] == "fake"
