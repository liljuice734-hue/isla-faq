"""Loads the approved documents. Each heading is one topic, and its text is the exact answer customers see."""
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


class DocumentError(Exception):
    pass


@dataclass(frozen=True)
class Topic:
    id: str
    document: str
    reviewed: str
    title: str
    phrases: tuple[str, ...]
    answer: str


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def read_document(path: Path) -> list[Topic]:
    """Returns nothing unless the document clearly says it is approved and when it was reviewed."""
    content = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    head, *sections = re.split(r"^## +", content, flags=re.M)
    title = re.search(r"^# +(.+)$", head, re.M)
    status = re.search(r"^Status: *(.*)$", head, re.M)
    reviewed = re.search(r"^Reviewed: *(.*)$", head, re.M)
    if not status or status.group(1).strip().lower() != "approved":
        return []
    if not title or not reviewed:
        raise DocumentError(f"{path.name} is approved but needs a title and a Reviewed date.")
    try:
        when = date.fromisoformat(reviewed.group(1).strip()).isoformat()
    except ValueError as error:
        raise DocumentError(f"{path.name} needs a Reviewed date such as 2026-12-31.") from error
    topics = []
    for section in sections:
        name, _, body = section.partition("\n")
        asked = re.search(r"^Also asked: *(.*)$", body, re.M)
        phrases = tuple(p.strip() for p in asked.group(1).split("|") if p.strip()) if asked else ()
        answer = re.sub(r"^Also asked:.*$", "", body, flags=re.M).strip()
        if not answer:
            raise DocumentError(f"{path.name}: '{name.strip()}' has no answer.")
        topics.append(Topic(f"{path.stem}/{_slug(name)}", title.group(1).strip(), when, name.strip(), phrases, answer))
    return topics


def load(folder: Path) -> list[Topic]:
    topics = [t for path in sorted(folder.glob("*.md")) for t in read_document(path)]
    if not topics:
        raise DocumentError(f"There are no approved documents in {folder}.")
    if len({t.id for t in topics}) != len(topics):
        raise DocumentError("Two topics in one document have the same heading.")
    return topics
