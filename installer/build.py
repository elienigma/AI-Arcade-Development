import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(version):
    static = ROOT / "frontend" / ".output" / "public"
    if not (static / "index.html").is_file():
        raise SystemExit("Run npm run generate inside frontend first.")
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--name", "AIArcade",
               "--specpath", "build", "--paths", str(ROOT), "--collect-submodules", "uvicorn"]
    for name in ("google.adk", "crewai", "litellm", "langchain_openai", "langgraph"):
        command.extend(["--collect-all", name])
    command.extend(["--add-data", f"{static}:web",
                    "--add-data", f"{ROOT / 'mystery' / 'solution.json'}:mystery", "launcher.py"])
    subprocess.run(command, cwd=ROOT, check=True)
    if sys.platform == "win32":
        compiler = shutil.which("ISCC.exe") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
        subprocess.run([compiler, f"/DAppVersion={version}", "installer/arcade.iss"], cwd=ROOT, check=True)
    else:
        deb(version)


def deb(version):
    target = ROOT / "build" / "deb"
    if target.exists():
        shutil.rmtree(target)
    control = target / "DEBIAN"
    desktop = target / "usr" / "share" / "applications"
    control.mkdir(parents=True)
    desktop.mkdir(parents=True)
    shutil.copytree(ROOT / "dist" / "AIArcade", target / "opt" / "ai-arcade", symlinks=True)
    (control / "control").write_text(
        f"Package: ai-arcade\nVersion: {version}\nArchitecture: amd64\n"
        "Maintainer: AI Arcade team\nDepends: libc6 (>= 2.35), xdg-utils\n"
        "Description: Three local AI Arcade games\n", encoding="utf-8")
    (desktop / "ai-arcade.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=AI Arcade\nExec=/opt/ai-arcade/AIArcade\n"
        "Terminal=true\nCategories=Game;\n", encoding="utf-8")
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", target,
                    ROOT / "dist" / f"AI-Arcade-{version}-amd64.deb"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version")
    version = parser.parse_args().version
    if len(version.split(".")) != 3 or not all(part.isdecimal() for part in version.split(".")):
        parser.error("Use a version such as 1.0.0.")
    build(version)
