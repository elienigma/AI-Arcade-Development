from pathlib import Path
from secrets import token_urlsafe

path = Path(__file__).resolve().with_name(".env")
if path.exists():
    print(".env already exists. Keeping your local settings.")
else:
    with path.open("x", encoding="utf-8") as stream:
        stream.write("LLM_PROVIDER=fake\n"
                     f"ARCADE_JWT_SECRET={token_urlsafe(48)}\n"
                     f"ARCADE_INTERNAL_SECRET={token_urlsafe(48)}\n"
                     f"POSTGRES_PASSWORD={token_urlsafe(24)}\n")
    print("Created local settings for practice mode.")
