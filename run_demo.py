"""Starts the demo on this PC only, with a random staff password the first time."""
import os
import secrets
from pathlib import Path

import uvicorn

ENV = Path(__file__).resolve().parent / ".env"
if not ENV.exists():
    ENV.write_text(f"FAQ_STAFF_PASSWORD={secrets.token_urlsafe(12)}\n", encoding="utf-8")
os.environ["FAQ_STAFF_PASSWORD"] = ENV.read_text(encoding="utf-8").strip().split("=", 1)[1]
print(f"Staff password is in {ENV}")
uvicorn.run("app.main:from_environment", factory=True, host="127.0.0.1", port=8030)
