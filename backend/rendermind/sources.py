"""Source ingestion for definition lists: '12. **Term** — definition' under '## Chapter' headings."""

import hashlib
import re
from pathlib import Path

from .schemas import Card, Evidence

MAX_BYTES = 5_000_000
_CARD = re.compile(r"^(\d+)\.\s+\*\*(.+?)\*\*\s+[—–-]\s+(.+)$")
_CHAPTER = re.compile(r"^##\s+Chapter\s+(\d+):\s*(.+)$")


class SourceError(ValueError):
    pass


def parse_cards(path: Path) -> tuple[str, list[Card]]:
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise SourceError(f"{path.name} is larger than {MAX_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceError(f"{path.name} is not UTF-8 text") from exc
    digest = hashlib.sha256(raw).hexdigest()
    origin = "supplementary" if re.search(r"^Definitions:\s*supplementary", text, re.M) else "source"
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
        raise SourceError(f"{path.name} has no lines like '1. **Term** — definition'")
    numbers = [c.number for c in cards]
    if len(set(numbers)) != len(numbers):
        raise SourceError("card numbers repeat")
    return digest, cards
