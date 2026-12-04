import argparse
import os
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICES = {"gateway": 8300, "mystery": 8301, "kitchen": 8302, "quiz": 8303}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("service", choices=[*SERVICES, "all", "web"])
    args = parser.parse_args()
    if args.service in SERVICES:
        import uvicorn
        uvicorn.run(f"{args.service}.main:app", host="127.0.0.1", port=SERVICES[args.service],
                    access_log=False, proxy_headers=False)
        return
    from shared.arcade import setting
    env = os.environ.copy()
    env.update(
        GATEWAY_URL="http://127.0.0.1:8300", WEB_URL="http://localhost:3100",
        NITRO_HOST="127.0.0.1", NITRO_PORT="3100", OTEL_SDK_DISABLED="true",
        CREWAI_DISABLE_TELEMETRY="true", SECURE_COOKIES=setting("SECURE_COOKIES", "0"),
        ARCADE_JWT_SECRET=setting("ARCADE_JWT_SECRET", secrets.token_urlsafe(48)),
        ARCADE_INTERNAL_SECRET=setting("ARCADE_INTERNAL_SECRET", secrets.token_urlsafe(48)),
    )
    processes = []
    try:
        if args.service == "all":
            for name in SERVICES:
                processes.append(subprocess.Popen([sys.executable, str(ROOT / "runner.py"), name], cwd=ROOT, env=env))
            remaining = set(SERVICES)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(160):
                for name in tuple(remaining):
                    path = "/api/health" if name == "gateway" else "/health"
                    try:
                        with opener.open(f"http://127.0.0.1:{SERVICES[name]}{path}", timeout=.5):
                            remaining.remove(name)
                    except OSError:
                        pass
                if not remaining:
                    break
                if any(process.poll() is not None for process in processes):
                    raise SystemExit("A game service failed to start. Read the messages above.")
                time.sleep(.2)
            if remaining:
                raise SystemExit("Game services failed readiness: " + ", ".join(sorted(remaining)))
        if not (ROOT / "frontend" / ".output" / "server" / "index.mjs").is_file():
            raise SystemExit("Build the frontend with npm ci and npm run build first.")
        processes.append(subprocess.Popen(["node", ".output/server/index.mjs"], cwd=ROOT / "frontend", env=env))
        print("Arcade: http://localhost:3100", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(.3)
        raise SystemExit("An arcade process exited. Check the messages above.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait()


if __name__ == "__main__":
    main()
