"""Smoke-test an installed player on a fresh release runner."""

import json
import os
import signal
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen


def check(executable):
    process = subprocess.Popen([executable], start_new_session=os.name != "nt")
    try:
        pending = {"gateway": (3100, "/api/health"), "mystery": (8301, "/health"),
                   "kitchen": (8302, "/health"), "quiz": (8303, "/health")}
        deadline = time.monotonic() + 120
        while pending and time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Player exited with status {process.returncode}")
            for service, (port, path) in list(pending.items()):
                try:
                    with urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
                        if json.load(response).get("status") == "ok":
                            del pending[service]
                except (URLError, TimeoutError):
                    pass
            if pending:
                time.sleep(1)
        if pending:
            raise RuntimeError(f"Services failed readiness: {', '.join(pending)}")
        with urlopen("http://127.0.0.1:3100/", timeout=5) as response:
            if b"__nuxt" not in response.read().lower():
                raise RuntimeError("Packaged frontend failed to load")
    finally:
        if os.name == "nt":
            if process.poll() is None:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=True)
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        process.wait(timeout=15)


if __name__ == "__main__":
    check(sys.argv[1])
