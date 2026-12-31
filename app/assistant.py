"""Decides what to do with a question: answer, offer choices, or hand over to a person.

An answer is always the approved text, word for word. Nothing is written by the model, so it cannot make up a price
or a promise, and no message can talk it into saying something else.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .knowledge import Topic

# Set with evaluation/practice.json only. See evaluation/run.py for how well they work on questions kept apart.
ANSWER_AT = 0.65
OFFER_AT = 0.50
CLEAR_LEAD = 0.10
WORD_WEIGHT = 0.3
MAX_CHOICES = 3

WANTS_PERSON = re.compile(
    r"\b(speak|talk|chat)\b.{0,20}\b(person|human|someone|somebody|agent|staff|manager)\b|\b(real|live) (person|human|agent)\b"
    r"|\b(call|phone) me\b|\bcomplain(t|ing)?\b|\bmanager\b", re.I)
# These need someone to look up a record, which this assistant cannot do.
OWN_RECORD = re.compile(
    r"\b(where|status|track\w*|late|still waiting|has(n't| not)?|not (yet )?(arrived|received|come)|never (arrived|came))\b.{0,40}"
    r"\bmy (order|parcel|delivery|refund|package|money|sofa|bed|fridge|cooker)\b"
    r"|\bmy (order|parcel|delivery|refund|package|money|sofa|bed|fridge|cooker)\b.{0,40}"
    r"\b(late|not (yet )?(arrived|received|come)|has ?n[o']t|hasnt|never (arrived|came)|still)\b"
    r"|\border (number|no\.?|#)? ?\d+", re.I)


COMMON = set("a an the i you we it is are do does did can could will would to of in on at for my your our me and or if when what "
             "how which be have has with from this that there was am im u so get".split())


def _words(text: str) -> set[str]:
    """Plain words with simple endings removed, so 'deliveries' and 'delivery' meet."""
    found = (w for w in re.findall(r"[a-z]+", text.lower()) if w not in COMMON and len(w) > 1)
    return {re.sub(r"(ies|y)$", "i", w) if len(w) > 4 and w.endswith(("ies", "y")) else re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w
            for w in found}


@dataclass
class Reply:
    kind: str  # answer, choices, handover
    topic: Topic | None = None
    choices: list[Topic] = field(default_factory=list)
    reason: str = ""  # no_match, person, record
    score: float = 0.0


class Assistant:
    def __init__(self, topics: list[Topic], embed: Callable[[list[str]], np.ndarray]):
        self.topics, self.embed = topics, embed
        texts, owners = [], []
        for index, topic in enumerate(topics):
            for text in (topic.title, *topic.phrases, f"{topic.title}. {topic.answer}"):
                texts.append(text)
                owners.append(index)
        self.vectors, self.owners = embed(texts), np.array(owners)
        self.words = [set().union(*(_words(x) for x, o in zip(texts, owners) if o == i)) for i in range(len(topics))]

    def rank(self, question: str) -> list[tuple[float, Topic]]:
        scores = self.vectors @ self.embed([question])[0]
        words = _words(question)
        weight = {w: 1 / (1 + sum(w in known for known in self.words)) for w in words}  # rare words count more
        total = sum(weight.values()) or 1
        best = [float(scores[self.owners == i].max()) + WORD_WEIGHT * sum(weight[w] for w in words & known) / total
                for i, known in enumerate(self.words)]
        return sorted(zip(best, self.topics), key=lambda pair: -pair[0])

    def ask(self, question: str) -> Reply:
        if WANTS_PERSON.search(question):
            return Reply("handover", reason="person")
        if OWN_RECORD.search(question):
            return Reply("handover", reason="record")
        ranked = self.rank(question)
        top, second = ranked[0], ranked[1] if len(ranked) > 1 else (0.0, None)
        if top[0] >= ANSWER_AT and top[0] - second[0] >= CLEAR_LEAD:
            return Reply("answer", topic=top[1], score=top[0])
        choices = [t for score, t in ranked[:MAX_CHOICES] if score >= OFFER_AT]
        if choices:
            return Reply("choices", choices=choices, score=top[0])
        return Reply("handover", reason="no_match", score=top[0])
