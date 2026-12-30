"""The text a person pastes into YouTube. Nothing here uploads or publishes."""

from .schemas import Package, Storyboard

TITLE_MAX = 100
CHAPTER_MIN_S = 10  # YouTube accepts no shorter chapter


def chapter_marks(scenes: list[tuple[float, float, str]]) -> list[str]:
    """One line for each (start, length, title). The first line must say 00:00."""
    kept = [(at, title) for i, (at, length, title) in enumerate(scenes) if i == 0 or length >= CHAPTER_MIN_S]
    return [f"{int(at) // 60:02}:{int(at) % 60:02} {title}" for at, title in kept]


def video_title(package: Package, part: str) -> str:
    whole = f"{package.title} | {part}" if part else package.title
    return whole if len(whole) <= TITLE_MAX else package.title


def youtube_text(board: Storyboard, marks: list[str]) -> str | None:
    package = board.package
    if package is None:
        return None
    first = board.scenes[0].kicker
    part = first if first.startswith("Part ") else ""
    about = (
        "The narration is an AI voice. AI agents wrote the explanations, and a second AI checked the facts."
    )
    lines = [
        "TITLE",
        video_title(package, part),
        "",
        "DESCRIPTION",
        package.description,
        "",
        "Chapters",
        *marks,
        "",
        about,
        "",
        "TAGS",
        ", ".join(package.tags),
        "",
        "THUMBNAIL WORDS",
        package.thumbnail,
    ]
    return "\n".join(lines) + "\n"
