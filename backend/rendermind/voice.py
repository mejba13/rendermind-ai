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


def narrate(text: str, wav: Path) -> tuple[list[Cue], float]:
    """Write a mono WAV padded with lead and tail silence. Returns cues and total seconds."""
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
    return result, len(padded) / rate
