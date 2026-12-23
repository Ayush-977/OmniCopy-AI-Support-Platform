"""Start a self-contained OmniCopy instance on loopback, using its own database."""

import os
import secrets
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn
from alembic.config import Config

from alembic import command


def open_workspace():
    url = "http://127.0.0.1:8000/"
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        try:
            with local.open(url + "health/ready", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.5)


def main():
    os.chdir(Path(__file__).resolve().parent)
    data = Path("data")
    data.mkdir(exist_ok=True, mode=0o700)
    secret = data / "local.key"
    if not secret.exists():
        with open(secret, "x", encoding="utf8") as stream:
            stream.write(secrets.token_urlsafe(48))
        secret.chmod(0o600)
    os.environ["SECRET_KEY"] = secret.read_text().strip()
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/omnicopy.db"
    os.environ["ALGORITHM"] = "HS256"
    command.upgrade(Config("alembic.ini"), "head")
    if "--open" in sys.argv:
        threading.Thread(target=open_workspace, daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
