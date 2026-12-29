"""Local Kokoro narration with caption timing taken from the model's own phoneme durations."""

import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from .config import settings
from .policy import Provider, require
from .schemas import Cue

LEAD_S = 0.5
TAIL_S = 0.9
CUE_CHARS = 74

# Spoken forms for terms the voice misreads. The caption keeps the written form.
PRONUNCIATION = {
    "GIGO": "guy-go",
    "GANs": "ganz",
    "RAG": "rag",
    "BERT": "Burt",
    "LangChain": "Lang Chain",
    "1980s-90s": "nineteen eighties and nineties",
    "1950s": "nineteen fifties",
    "1980s": "nineteen eighties",
    "1990s": "nineteen nineties",
}


def spoken(text: str) -> str:
    for written, said in PRONUNCIATION.items():
        text = re.sub(rf"(?<!\w){re.escape(written)}(?!\w)", said, text)
    return text


def split_cues(text: str) -> list[str]:
    """Break narration at sentences, then clauses, then words, so each cue fits two lines."""
    cues: list[str] = []
    for sentence in re.split(r"(?<=[.?!])\s+", text.strip()):
        while len(sentence) > CUE_CHARS:
            window = sentence[: CUE_CHARS + 1]
            cut = max(window.rfind(m) + 1 for m in (", ", ": ", "; "))
            if cut < CUE_CHARS // 3:
                # Even halves read better than one full cue and a stray word.
                half = min(CUE_CHARS, len(sentence) // 2 + 8)
                cut = sentence.rfind(" ", 0, half)
            if cut <= 0:
                cut = CUE_CHARS
            cues.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            cues.append(sentence)
    return cues


@lru_cache(maxsize=1)
def _engine():  # type: ignore[no-untyped-def]
    from kokoro_onnx import Kokoro

    model, voices = settings.model_dir / "kokoro-v1.0.onnx", settings.model_dir / "voices-v1.0.bin"
    if not model.exists() or not voices.exists():
        raise FileNotFoundError(f"Voice model missing in {settings.model_dir}. See docs/INSTALL.md")
    return Kokoro(str(model), str(voices))


# How the mouth looks for each sound: how far it opens, how wide it is, how round it is.
_SHAPES = {
    "mbp": (0.0, 0.3, 0.0),
    "fv": (0.10, 0.4, 0.0),
    "wʊuʍ": (0.22, 0.0, 1.0),
    "oɔOQ": (0.55, 0.0, 0.75),
    "ɹrʃʒʧʤ": (0.20, 0.1, 0.45),
    "aɑæAIWʌɐ": (0.85, 0.55, 0.0),
    "eɛəɜɚᵊY": (0.50, 0.6, 0.0),
    "iɪj": (0.28, 1.0, 0.0),
    "θðlnŋtdszkɡghɾT": (0.24, 0.5, 0.0),
}
MOUTH = {sound: shape for sounds, shape in _SHAPES.items() for sound in sounds}
REST = (0.0, 0.6, 0.0)


def mouth_track(timings: list) -> list[list[float]]:  # type: ignore[type-arg]
    """Turn phoneme times into [seconds, open, wide, round] keys. The mouth closes in every pause."""
    track: list[list[float]] = [[0.0, *REST]]
    ended = 0.0
    for t in timings:
        shape = MOUTH.get(t.phoneme)
        if shape is None:
            continue
        start, end = t.start + LEAD_S, t.end + LEAD_S
        if start - ended > 0.12:
            track += [[round(ended + 0.05, 3), *REST], [round(start - 0.05, 3), *REST]]
        track.append([round((start + end) / 2, 3), *shape])
        ended = end
    return sorted([*track, [round(ended + 0.10, 3), *REST]])


def narrate(text: str, wav: Path) -> tuple[list[Cue], float, list[list[float]]]:
    """Write a mono WAV padded with lead and tail silence. Returns cues, total seconds and mouth keys."""
    import soundfile as sf

    require(Provider.KOKORO_LOCAL)
    engine = _engine()
    cues = split_cues(text)
    tok = engine.tokenizer
    phonemes = [tok.known(tok.phonemize(spoken(c), "en-us")).strip() for c in cues]
    audio, rate, timings = engine.create_timed(
        " ".join(phonemes), settings.voice, speed=settings.voice_speed, is_phonemes=True
    )
    sounds = [t for t in timings if not t.phoneme.isspace()]
    counts = [sum(not ch.isspace() for ch in p) for p in phonemes]
    if len(sounds) != sum(counts):
        raise RuntimeError(f"voice timing mismatch: {len(sounds)} sounds for {sum(counts)} phonemes")
    result, position = [], 0
    for cue, count in zip(cues, counts, strict=True):
        first, last = sounds[position], sounds[position + count - 1]
        result.append(Cue(start=round(first.start + LEAD_S, 3), end=round(last.end + LEAD_S, 3), text=cue))
        position += count
    padded = np.concatenate([np.zeros(int(LEAD_S * rate)), audio, np.zeros(int(TAIL_S * rate))])
    sf.write(wav, padded.astype(np.float32), rate, subtype="PCM_16")
    return result, len(padded) / rate, mouth_track(timings)
