import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)).resolve()
PORTS = {"gateway": 3100, "mystery": 8301, "kitchen": 8302, "quiz": 8303}


def service(name):
    import uvicorn
    if name == "gateway":
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles
        from gateway.main import app
        assets = ROOT / "web"
        app.mount("/_nuxt", StaticFiles(directory=assets / "_nuxt"), name="nuxt")

        @app.get("/{path:path}")
        def page(path: str):
            from fastapi import HTTPException
            if path.startswith("api/") or path.startswith("."):
                raise HTTPException(404)
            return FileResponse(assets / "index.html")
    elif name == "mystery":
        from mystery.main import app
    elif name == "kitchen":
        from kitchen.main import app
    else:
        from quiz.main import app
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ["ARCADE_PORT_" + name.upper()]),
                proxy_headers=False, access_log=False)


def choose_port(preferred):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        try:
            listener.bind(("127.0.0.1", preferred))
        except OSError:
            listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--service" and sys.argv[2] in PORTS:
        service(sys.argv[2])
        return
    folder = (Path(os.environ.get("APPDATA", Path.home())) / "AIArcade" if sys.platform == "win32"
              else Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ai-arcade")
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    ports = {name: choose_port(port) for name, port in PORTS.items()}
    endpoint = f"http://127.0.0.1:{ports['gateway']}"
    env = os.environ.copy()
    env.update(ARCADE_DATA=str(folder), ARCADE_PLAYER_SETTINGS=str(folder / "settings.json"),
               ARCADE_JWT_SECRET=secrets.token_urlsafe(48), ARCADE_INTERNAL_SECRET=secrets.token_urlsafe(48),
               WEB_URL=endpoint, SECURE_COOKIES="0", OTEL_SDK_DISABLED="true",
               CREWAI_DISABLE_TELEMETRY="true")
    for name, port in ports.items():
        env["ARCADE_PORT_" + name.upper()] = str(port)
        if name != "gateway":
            env[name.upper() + "_URL"] = f"http://127.0.0.1:{port}"
    command = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(ROOT / "launcher.py")]
    children = []
    try:
        for name in ports:
            children.append(subprocess.Popen([*command, "--service", name], env=env))
        import urllib.request
        for _ in range(160):
            try:
                with urllib.request.urlopen(endpoint + "/api/health", timeout=.5):
                    break
            except OSError:
                time.sleep(.15)
        else:
            raise SystemExit("The Arcade could not start.")
        print(f"AI Arcade is running at {endpoint}. Keep this window open.")
        threading.Thread(target=webbrowser.open, args=(endpoint,), daemon=True).start()
        while all(child.poll() is None for child in children):
            time.sleep(.3)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            child.wait()


if __name__ == "__main__":
    main()
