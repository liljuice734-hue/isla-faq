"""HTTP API: customer chat, handover to staff, and the staff page."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .assistant import Assistant
from .knowledge import Topic, load

ROOT = Path(__file__).resolve().parents[1]
SESSION_HOURS = 8
SCHEMA = """
CREATE TABLE IF NOT EXISTS requests(
  id INTEGER PRIMARY KEY, created TEXT NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, message TEXT NOT NULL,
  done TEXT);
CREATE TABLE IF NOT EXISTS gaps(question TEXT PRIMARY KEY, times INTEGER NOT NULL, last TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, expires TEXT NOT NULL);
"""


def now() -> datetime:
    return datetime.now(timezone(timedelta(hours=2))).replace(tzinfo=None, microsecond=0)


def clean_phone(value: str) -> str:
    match = re.fullmatch(r"(?:\+?260|0)([79]\d{8})", re.sub(r"[\s()-]", "", value))
    if not match:
        raise ValueError("Enter a Zambian mobile number, for example 097 000 0000.")
    return "+260" + match.group(1)


def hide_personal(text: str) -> str:
    """Unanswered questions are kept so staff can improve the documents. Contact details are not needed for that."""
    text = re.sub(r"\S+@\S+", "[email]", text)
    return re.sub(r"\+?\d[\d\s-]{4,}\d", "[number]", text)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Question(Body):
    question: str = Field(min_length=2, max_length=300)


class NewRequest(Body):
    name: str = Field(min_length=2, max_length=80)
    phone: Annotated[str, AfterValidator(clean_phone)]
    message: str = Field(min_length=2, max_length=1000)


class Login(Body):
    password: str = Field(min_length=1, max_length=200)


class Limiter:
    """In memory, for one server process."""

    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds, self.hits = limit, seconds, defaultdict(deque)

    def check(self, request: Request) -> None:
        moment, seen = time.monotonic(), self.hits[request.client.host if request.client else "unknown"]
        while seen and seen[0] < moment - self.seconds:
            seen.popleft()
        if len(seen) >= self.limit:
            raise HTTPException(429, "Too many messages at once. Please wait a little and try again.")
        seen.append(moment)


def show(topic: Topic) -> dict:
    return {"id": topic.id, "title": topic.title, "answer": topic.answer, "document": topic.document, "reviewed": topic.reviewed}


def create_app(assistant: Assistant, db_path: Path | str, staff_password: str, secure_cookie: bool = False) -> FastAPI:
    if len(staff_password) < 10:
        raise ValueError("The staff password must be at least 10 characters.")
    salt = secrets.token_bytes(16)
    derive = lambda text: hashlib.scrypt(text.encode(), salt=salt, n=2**14, r=8, p=1)  # noqa: E731
    password_hash = derive(staff_password)
    token_hash = lambda token: hashlib.sha256(token.encode()).hexdigest()  # noqa: E731
    asking, requesting, logins = Limiter(30, 60), Limiter(5, 600), Limiter(5, 300)
    by_id = {t.id: t for t in assistant.topics}

    @contextmanager
    def database():
        c = sqlite3.connect(str(db_path), timeout=10)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    with database() as c:
        c.executescript(SCHEMA)

    app = FastAPI(title="Isla FAQ Assistant", version="0.1.0")

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        response.headers["Cache-Control"] = "no-store"
        return response

    def staff_only(faq_staff: Annotated[str | None, Cookie()] = None) -> str:
        if faq_staff:
            with database() as c:
                if c.execute("SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                             (token_hash(faq_staff), now().isoformat())).fetchone():
                    return faq_staff
        raise HTTPException(401, "Please sign in.")

    Staff = Annotated[str, Depends(staff_only)]

    @app.post("/api/ask")
    def ask(body: Question, request: Request):
        asking.check(request)
        reply = assistant.ask(body.question)
        if reply.kind == "handover" and reply.reason == "no_match":
            question = hide_personal(body.question).lower().rstrip("?!. ")
            with database() as c:
                c.execute("INSERT INTO gaps VALUES(?,1,?) ON CONFLICT(question) DO UPDATE SET times=times+1, last=excluded.last",
                          (question, now().isoformat()))
        return {"kind": reply.kind, "reason": reply.reason, "topic": show(reply.topic) if reply.topic else None,
                "choices": [{"id": t.id, "title": t.title} for t in reply.choices]}

    @app.get("/api/topics")
    def topics():
        return [{"id": t.id, "title": t.title, "document": t.document} for t in assistant.topics]

    @app.get("/api/topics/{topic_id:path}")
    def topic(topic_id: str):
        if topic_id not in by_id:
            raise HTTPException(404, "That topic no longer exists.")
        return show(by_id[topic_id])

    @app.post("/api/requests", status_code=201)
    def new_request(body: NewRequest, request: Request):
        requesting.check(request)
        with database() as c:
            number = c.execute("INSERT INTO requests(created,name,phone,message) VALUES(?,?,?,?)",
                               (now().isoformat(), body.name, body.phone, body.message)).lastrowid
        return {"number": number}

    @app.post("/api/staff/login", status_code=204)
    def login(body: Login, request: Request, response: Response):
        logins.check(request)
        if not hmac.compare_digest(derive(body.password), password_hash):
            raise HTTPException(401, "That password is not right.")
        token = secrets.token_urlsafe(32)
        with database() as c:
            c.execute("DELETE FROM sessions WHERE expires<=?", (now().isoformat(),))
            c.execute("INSERT INTO sessions VALUES(?,?)", (token_hash(token), (now() + timedelta(hours=SESSION_HOURS)).isoformat()))
        response.set_cookie("faq_staff", token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
                            secure=secure_cookie, path="/api")

    @app.post("/api/staff/logout", status_code=204)
    def logout(session: Staff, response: Response):
        with database() as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(session),))
        response.delete_cookie("faq_staff", path="/api")

    @app.get("/api/staff/inbox")
    def inbox(_: Staff):
        with database() as c:
            return {
                "requests": [dict(r) for r in c.execute("SELECT * FROM requests ORDER BY done IS NOT NULL, id DESC LIMIT 200")],
                "gaps": [dict(r) for r in c.execute("SELECT * FROM gaps ORDER BY times DESC, last DESC LIMIT 100")],
                "documents": sorted({(t.document, t.reviewed) for t in assistant.topics}),
            }

    @app.post("/api/staff/requests/{number}/done", status_code=204)
    def finish(number: int, _: Staff):
        with database() as c:
            if not c.execute("UPDATE requests SET done=? WHERE id=? AND done IS NULL", (now().isoformat(), number)).rowcount:
                raise HTTPException(409, "That request is already done or does not exist.")

    @app.delete("/api/staff/gaps", status_code=204)
    def remove_gap(question: Annotated[str, Field(max_length=400)], _: Staff):
        with database() as c:
            c.execute("DELETE FROM gaps WHERE question=?", (question,))

    app.mount("/", StaticFiles(directory=ROOT / "app" / "web", html=True))
    return app


def from_environment() -> FastAPI:
    from .model import Embedder
    password = os.environ.get("FAQ_STAFF_PASSWORD")
    if not password:
        raise RuntimeError("Set FAQ_STAFF_PASSWORD (at least 10 characters) before starting.")
    return create_app(Assistant(load(ROOT / "documents"), Embedder()), os.environ.get("FAQ_DB", str(ROOT / "faq.db")), password,
                      secure_cookie=os.environ.get("FAQ_HTTPS") == "1")
