"""Measures the assistant.   python evaluation/run.py practice|final [--show]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.assistant import Assistant  # noqa: E402
from app.knowledge import load  # noqa: E402
from app.model import Embedder  # noqa: E402

LABELS = {"right": "Right answer", "offered": "Offered choices that include the right one", "wrong": "Wrong answer",
          "missed": "Known topic, but not answered or offered", "handed": "Handed to a person, as it should be",
          "choices": "Offered choices when it should hand over", "invented": "Answered when it should hand over"}


def judge(expected: str | None, reply) -> str:
    if expected is None:
        return {"handover": "handed", "choices": "choices", "answer": "invented"}[reply.kind]
    if reply.kind == "answer":
        return "right" if reply.topic.id == expected else "wrong"
    return "offered" if expected in [t.id for t in reply.choices] else "missed"


def measure(name: str, show: bool = False) -> dict[str, int]:
    assistant = Assistant(load(ROOT / "documents"), Embedder())
    counts = dict.fromkeys(LABELS, 0)
    for item in json.loads((ROOT / "evaluation" / f"{name}.json").read_text(encoding="utf-8")):
        reply = assistant.ask(item["question"])
        result = judge(item["topic"], reply)
        counts[result] += 1
        if show:
            near = [(round(s, 2), t.id.split("/")[1]) for s, t in assistant.rank(item["question"])[:2]]
            print(f"{result:9} {reply.reason or reply.kind:9} {item['question'][:58]:58} {near}")
    return counts


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("practice", "final"):
        sys.exit(__doc__)
    counts = measure(sys.argv[1], "--show" in sys.argv)
    for key, label in LABELS.items():
        print(f"{counts[key]:3}  {label}")
