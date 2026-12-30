"""What earlier checks teach the next run.

Every fact check labels its problems with a fixed kind, and every rejected answer has a known cause. This module counts
them and picks advice that is written here, in code. Text from an agent or a lesson never reaches another prompt, so one
project cannot instruct the next. No model is trained: this is feedback in the prompt.
"""

import re
from collections import Counter
from collections.abc import Iterable
from typing import Literal

from sqlalchemy import select

from .db import AgentAttempt, Session
from .schemas import Artifact

RECENT = 400  # attempts; older habits stop counting
SEEN_AT_LEAST = 2  # one problem is an accident, two are a habit
MOST = 4

Kind = Literal["absolute", "wrong-fact", "visual", "label", "example", "contradiction", "unclear", "other"]

ADVICE: dict[str, tuple[str, str]] = {
    "absolute": (
        "Claims without exceptions",
        'Check every "always", "every", "must", "requires" and "correct". If one real exception exists, write "often" or "can".',
    ),
    "wrong-fact": (
        "Facts that were wrong",
        "State only what the definition says or what is textbook knowledge. Leave a point out when you are not sure of it.",
    ),
    "visual": (
        "Pictures that taught the wrong idea",
        "Read the picture without the words. An arrow means it happens next, a loop means it repeats, nesting means it is a "
        "part of. Mark an optional step as optional.",
    ),
    "label": (
        "Wrong or loose labels",
        "Use the standard name of each part. Bars need a label that says what is compared, and shares of one whole must not "
        "add up to more than 1.",
    ),
    "example": (
        "Examples that did not fit",
        "Follow one example from start to end and check that each step shows this exact term, not a neighbouring idea.",
    ),
    "contradiction": (
        "Words and picture that disagreed",
        "Compare the definition, the explanation and the labels before you answer. All three must say the same thing.",
    ),
    "unclear": (
        "Sentences a beginner could misread",
        "Name the thing you mean instead of 'it' or 'this', and explain a technical word the first time you use it.",
    ),
    "length": (
        "Explanations of the wrong length",
        "Count the characters of each explanation before you answer, and stay inside the stated range.",
    ),
    "format": (
        "Labels too long for the picture",
        "Keep every label within 24 characters and every token within 10. Shorten the words, do not cut them off.",
    ),
}

_CAUSES = (
    ("length", re.compile(r"explanation")),
    ("format", re.compile(r"at most \d+ character|label|token|visual", re.I)),
)


class Note(Artifact):
    kind: str
    title: str
    advice: str
    count: int


class Learned(Artifact):
    checks: int
    clean: int
    notes: list[Note]


def kinds_of(role: str, outcome: str, output: dict) -> list[str]:
    if role == "fact-check":
        return [str(i.get("kind", "other")) for i in output.get("issues", []) if isinstance(i, dict)]
    if outcome.startswith("invalid"):
        return [kind for kind, cause in _CAUSES if cause.search(outcome)][:1]
    return []


def learn(attempts: Iterable[tuple[str, str, dict]]) -> Learned:
    counts: Counter[str] = Counter()
    checks = clean = 0
    for role, outcome, output in attempts:
        if role == "fact-check" and outcome == "valid":
            checks += 1
            clean += not output.get("issues")
        counts.update(kinds_of(role, outcome, output))
    notes = [
        Note(kind=kind, title=ADVICE[kind][0], advice=ADVICE[kind][1], count=count)
        for kind, count in counts.most_common()
        if kind in ADVICE and count >= SEEN_AT_LEAST
    ]
    return Learned(checks=checks, clean=clean, notes=notes[:MOST])


async def learned() -> Learned:
    rows = select(AgentAttempt.role, AgentAttempt.outcome, AgentAttempt.output)
    async with Session() as db:
        found = await db.execute(rows.order_by(AgentAttempt.created_at.desc()).limit(RECENT))
        return learn((role, outcome, output) for role, outcome, output in found)


def as_prompt(notes: list[Note]) -> str:
    if not notes:
        return ""
    lines = "\n".join(f"- {n.advice}" for n in notes)
    return (
        f"\nEarlier videos in this studio were sent back for these reasons. Avoid them this time:\n{lines}\n"
    )
