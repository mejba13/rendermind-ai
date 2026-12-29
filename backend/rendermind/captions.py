from .schemas import Cue, Finding


def _stamp(seconds: float, mark: str) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}{mark}{ms % 1000:03}"


def wrap(text: str, width: int = 42) -> str:
    if len(text) <= width:
        return text
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    cut = min(spaces, key=lambda i: abs(i - len(text) / 2), default=None)
    return text if cut is None else f"{text[:cut]}\n{text[cut + 1 :]}"


def to_srt(cues: list[Cue]) -> str:
    blocks = (
        f"{i}\n{_stamp(c.start, ',')} --> {_stamp(c.end, ',')}\n{wrap(c.text)}\n"
        for i, c in enumerate(cues, 1)
    )
    return "\n".join(blocks)


def to_vtt(cues: list[Cue]) -> str:
    body = "\n".join(f"{_stamp(c.start, '.')} --> {_stamp(c.end, '.')}\n{wrap(c.text)}\n" for c in cues)
    return f"WEBVTT\n\n{body}"


def check(cues: list[Cue], duration: float) -> list[Finding]:
    found: list[Finding] = []

    def block(message: str, cue: Cue) -> None:
        found.append(Finding(rule="captions", severity="blocking", message=message, timecode=cue.start))

    for cue in cues:
        if cue.end <= cue.start:
            block("caption ends before it starts", cue)
        if cue.end > duration + 0.05:
            block("caption runs past the end of the video", cue)
        if any(len(line) > 48 for line in wrap(cue.text).splitlines()):
            block("caption line is longer than 48 characters", cue)
    for a, b in zip(cues, cues[1:], strict=False):
        if b.start < a.end:
            block("captions overlap", b)
    return found
