"""The video standard as numbers and rules. Prompts, gates, the splitter and the studio all read it from here.

docs/VIDEO_STANDARD.md explains the same rules for people. A test keeps the numbers in both places equal.
"""

import re
from collections.abc import Sequence

from .schemas import Card, Finding, Package, Storyboard
from .voice import LEAD_S, TAIL_S

MIN_S, MAX_S = 60, 300
TARGET_S = 285  # what planning aims for, so a slow reading still ends before MAX_S
CHARS_PER_S = 14.0  # measured on 2026-12-30 with am_michael at speed 0.95: 14.0 to 15.7 on long text
SENTENCE_WORDS = 24
THUMBNAIL_WORDS = 5
FRAME_S = 48  # the opening and the closing scene together, with the agent's hook and takeaway
CHAPTER_S = 7

# A video with few terms has room to explain each one longer.
SHORT_LESSON = 3
EXPLANATION = {"few": (480, 800), "many": (300, 480)}
SLACK = 1.1  # agents count characters badly, so a little over the limit is accepted

WEAK_OPENINGS = re.compile(
    r"^\s*(hello|hi\b|welcome|today\b|in this (video|lesson|class)|have you ever|imagine|let'?s|let us|are you ready)",
    re.I,
)

WRITING = f"""How we write. These rules apply to every spoken or shown word:
- Open with the most useful or surprising true point. Never warm up.
- One idea in each sentence. Most sentences have 8 to 16 words, and none has more than {SENTENCE_WORDS}.
- Strong verbs and concrete things: a spam filter, a photo of a cat, a price. No filler such as "basically", "very",
  "it is important to note" or "in today's world".
- Speak to one person as "you". Use the active voice.
- Power comes from being clear and true. No hype, no invented numbers, no promises.
- Be exact about limits. Write "often", "can" or "usually" when there are exceptions, and never turn an option into a must."""


def speech_s(text: str) -> float:
    """How long the voice needs for one scene, silence at both ends included."""
    return len(text) / CHARS_PER_S + LEAD_S + TAIL_S


def explanation_range(terms: int) -> tuple[int, int]:
    return EXPLANATION["few" if terms <= SHORT_LESSON else "many"]


def _planned_s(cards: Sequence[Card]) -> float:
    high = explanation_range(len(cards))[1]
    chapters = len({c.chapter for c in cards})
    opening = CHAPTER_S * chapters if chapters > 1 else 0
    return FRAME_S + opening + sum(speech_s(f"{c.term}. {c.definition} ") + high / CHARS_PER_S for c in cards)


def _packed(cards: Sequence[Card], limit: float) -> list[int]:
    sizes: list[int] = []
    start = 0
    for end in range(1, len(cards) + 1):
        if end - start > 1 and _planned_s(cards[start:end]) > limit:
            sizes.append(end - 1 - start)
            start = end - 1
    return [*sizes, len(cards) - start]


def plan_parts(cards: Sequence[Card]) -> list[int]:
    """How many terms each video gets: as few videos as fit the standard, all of a similar length."""
    best = _packed(cards, TARGET_S)
    for limit in range(TARGET_S, MIN_S, -5):
        sizes = _packed(cards, limit)
        if len(sizes) > len(best):
            break
        best = sizes
    return best


def minutes(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


def _length(seconds: float, measured: bool) -> list[Finding]:
    if MIN_S <= seconds <= MAX_S:
        return []
    side = "shorter than 1 minute" if seconds < MIN_S else "longer than 5 minutes"
    fix = "Add terms or explain more." if seconds < MIN_S else "Split the lesson or shorten the explanations."
    how = "The finished video is" if measured else "The words need about"
    message = f"{how} {minutes(seconds)}. That is {side}. {fix}"
    return [Finding(rule="video-length", severity="blocking", message=message)]


def check_file(seconds: float) -> list[Finding]:
    return _length(seconds, measured=True)


def planned_seconds(board: Storyboard) -> float:
    return sum(speech_s(s.narration) for s in board.scenes)


def check_board(board: Storyboard) -> list[Finding]:
    """The part of the standard that a program can prove before anything is rendered."""
    found = _length(planned_seconds(board), measured=False)
    for scene in board.scenes:
        longest = max((len(s.split()) for s in re.split(r"(?<=[.?!])\s+", scene.explanation)), default=0)
        if longest > SENTENCE_WORDS:
            message = f"One spoken sentence has {longest} words. The standard is {SENTENCE_WORDS} at most."
            found.append(Finding(rule="writing", severity="warning", scene_id=scene.id, message=message))
    return found


def package_problems(package: Package) -> list[str]:
    """Rules for the opening, the thumbnail and the listing that a schema cannot express."""
    found = []
    if WEAK_OPENINGS.search(package.hook):
        found.append("hook: start with the point itself, not with a greeting or a warm-up")
    if len(package.thumbnail.split()) > THUMBNAIL_WORDS:
        found.append(f"thumbnail: use at most {THUMBNAIL_WORDS} words")
    shown = [package.title, package.description, *package.tags]
    if any(re.search(r"[<>]|https?://", text) for text in shown):
        found.append("title, description and tags: no links and no < or >")
    if re.search(r"\bpart \d+", package.title, re.I):
        found.append("title: leave out the part number, the studio adds it")
    return found


def problem_in_range(length: int, terms: int) -> str | None:
    low, high = explanation_range(terms)
    if low / SLACK <= length <= high * SLACK:
        return None
    return f"explanation has {length} characters, write {low} to {high}"


def summary() -> dict[str, object]:
    """For the studio, so the screens never repeat a number by hand."""
    return {
        "min_s": MIN_S,
        "max_s": MAX_S,
        "sentence_words": SENTENCE_WORDS,
        "thumbnail_words": THUMBNAIL_WORDS,
    }
