from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = int(os.environ.get("ARGUS_PORT", "8000"))
URL = f"http://{HOST}:{PORT}/"


def _port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def _ensure_dependencies() -> None:
    required = ["fastapi", "uvicorn", "pydantic", "yaml", "requests", "numpy"]
    missing = []
    for package in required:
        probe = "PyYAML" if package == "yaml" else package
        result = subprocess.run([sys.executable, "-c", f"import {package}"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode != 0:
            missing.append(probe)
    if missing:
        print("Installing ARGUS dependencies first time...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT)


def main() -> int:
    os.chdir(ROOT)
    print("Starting ARGUS App Mode...")
    _ensure_dependencies()

    if _port_open(HOST, PORT):
        print(f"ARGUS already running at {URL}")
        webbrowser.open(URL)
        return 0

    cmd = [sys.executable, "-m", "uvicorn", "argus_core.api.main:app", "--host", HOST, "--port", str(PORT)]
    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = open(log_dir / "argus_app.log", "a", encoding="utf-8")

    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)

    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=log_file, stderr=subprocess.STDOUT, creationflags=creationflags)

    for _ in range(30):
        if _port_open(HOST, PORT):
            print(f"ARGUS is online: {URL}")
            webbrowser.open(URL)
            print("You can close this launcher window. Keep the ARGUS server window open while using the app.")
            return 0
        time.sleep(0.5)

    print("ARGUS took too long to start. Check logs/argus_app.log")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
