"""Source ingestion for definition lists: '12. **Term** — definition' under '## Chapter' headings."""

import hashlib
import re
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path

from .schemas import Card, Evidence

MAX_BYTES = 5_000_000
MAX_PARTS = 100
EXCERPT = "   > "  # the pasted passage under a term, kept for the reader of the file
_CARD = re.compile(r"^(\d+)\.\s+\*\*(.+?)\*\*\s+[—–-]\s+(.+)$")
_CHAPTER = re.compile(r"^##\s+Chapter\s+(\d+):\s*(.+)$")
_PART = re.compile(r"^Series: part (\d+) of (\d+)$", re.M)
_ADDED = re.compile(r"^Definitions:\s*supplementary.*$", re.M)


class SourceError(ValueError):
    pass


@dataclass(frozen=True)
class Part:
    """Which video of a series a source file is for."""

    number: int
    of: int


def part_of(path: Path) -> Part | None:
    found = _PART.search(path.read_text("utf-8"))
    return Part(int(found[1]), int(found[2])) if found else None


def split(text: str, sizes: list[int]) -> list[str]:
    """Cut a lesson into files with the given number of cards, in file order. Card lines stay exactly as they were written."""
    lines = text.splitlines()
    intro: list[str] = []
    cards: list[tuple[str, str]] = []
    chapter = ""
    for line in lines:
        if _CHAPTER.match(line):
            chapter = line
        elif _CARD.match(line):
            cards.append((chapter, line))
        elif cards and line.startswith(EXCERPT):
            cards[-1] = (cards[-1][0], f"{cards[-1][1]}\n{line}")
        elif not cards and not chapter and not _PART.match(line):
            intro.append(line)
    added = _ADDED.search(text)
    if added and added[0] not in intro:
        intro.append(added[0])
    if sum(sizes) != len(cards):
        raise ValueError(f"the parts hold {sum(sizes)} cards, the lesson has {len(cards)}")
    ends = list(accumulate(sizes))
    groups = [cards[end - size : end] for size, end in zip(sizes, ends, strict=True)]
    if len(groups) > MAX_PARTS:
        raise SourceError(f"This makes {len(groups)} videos. The limit is {MAX_PARTS}")
    files = []
    total = 0
    for number, group in enumerate(groups, 1):
        out = [*intro, "", f"Series: part {number} of {len(groups)}", ""]
        heading = ""
        for chapter, line in group:
            if chapter != heading:
                out += ["", chapter, ""]
                heading = chapter
            out.append(line)
        files.append("\n".join(out).strip() + "\n")
        # The intro and the headings repeat in every part, so a small upload could grow without a limit.
        total += len(files[-1].encode())
        if total > 2 * MAX_BYTES:
            raise SourceError("The text before the first term is too long to repeat in every video")
    return files


def parse_cards(path: Path) -> tuple[str, list[Card]]:
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise SourceError(f"{path.name} is larger than {MAX_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceError(f"{path.name} is not UTF-8 text") from exc
    digest = hashlib.sha256(raw).hexdigest()
    return digest, parse_text(text, digest, path.name)


def parse_text(text: str, digest: str = "", name: str = "The lesson") -> list[Card]:
    origin = "supplementary" if _ADDED.search(text) else "source"
    cards: list[Card] = []
    chapter = (0, "")
    for number, line in enumerate(text.splitlines(), 1):
        if m := _CHAPTER.match(line):
            chapter = (int(m[1]), m[2].strip())
        elif m := _CARD.match(line):
            evidence = Evidence(source_sha256=digest, line=number, quote=line.strip(), origin=origin)
            cards.append(
                Card(
                    number=int(m[1]),
                    term=m[2].strip(),
                    definition=m[3].strip(),
                    chapter=chapter[0],
                    chapter_title=chapter[1],
                    evidence=evidence,
                )
            )
    if not cards:
        raise SourceError(f"{name} has no lines like '1. **Term** — definition'")
    numbers = [c.number for c in cards]
    if len(set(numbers)) != len(numbers):
        raise SourceError("card numbers repeat")
    return cards
