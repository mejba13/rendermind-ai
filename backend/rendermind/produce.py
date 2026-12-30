"""Scene production and final assembly. Every output is content-addressed, so a retry reuses finished work."""

import hashlib
import json
import math
import shutil
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

from . import captions, media, publish, render, standard, voice
from .config import settings
from .schemas import Artifact, Cue, Finding, Scene, Storyboard


class SceneResult(Artifact):
    scene_id: str
    key: str
    directory: str
    seconds: float
    frames: int
    cues: list[Cue]
    findings: list[Finding]


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def scene_key(scene: Scene, size: tuple[int, int]) -> str:
    """Changes when the scene, the template, the voice or the output size changes, and only then."""
    spec = json.dumps(
        [
            scene.digest(),
            size,
            render.FPS,
            settings.render_samples,
            settings.voice,
            settings.voice_speed,
            voice.PRONUNCIATION,
            voice.LEAD_S,
            voice.TAIL_S,
            sha256(render.TEMPLATE),
            [sha256(f) for f in render.FONTS.values()],
            sha256(render.PRESENTER) if scene.host else None,
        ],
        sort_keys=True,
    )
    return hashlib.sha256(spec.encode()).hexdigest()[:32]


def produce_scene(
    scene: Scene,
    size: tuple[int, int],
    on_frame: Callable[[int, int], None] | None = None,
    stop: threading.Event | None = None,
) -> SceneResult:
    key = scene_key(scene, size)
    final = settings.data_dir / "scenes" / key
    manifest = final / "result.json"
    if manifest.exists():
        return SceneResult.model_validate_json(manifest.read_text())
    work = settings.data_dir / "work" / f"{key}-{uuid.uuid4().hex[:8]}"
    work.mkdir(parents=True)
    try:
        cues, seconds, mouth = voice.narrate(scene.narration, work / "voice.wav")
        frames = math.ceil(seconds * render.FPS)
        layout = render.render(
            scene,
            frames,
            size,
            work / "render",
            on_frame=(lambda n: on_frame(n, frames)) if on_frame else None,
            stop=stop,
            mouth=mouth,
        )
        media.encode_scene(work / "render", frames, work / "video.mp4", closing=scene.kind == "outro")
        info = media.probe(work / "video.mp4")["streams"][0]
        if (info["width"], info["height"], int(info["nb_frames"])) != (*size, frames):
            raise media.MediaError(f"{scene.id}: encoded file does not match the plan")
        _pad_audio(work / "voice.wav", frames)
        shutil.copy(work / "render" / f"f_{max(1, int(frames * 0.85)):04}.jpg", work / "poster.jpg")
        (work / "layout.json").write_text(json.dumps(layout))
        (work / "scene.json").write_text(scene.model_dump_json(indent=2))
        shutil.rmtree(work / "render")
        result = SceneResult(
            scene_id=scene.id,
            key=key,
            directory=str(final),
            seconds=frames / render.FPS,
            frames=frames,
            cues=cues,
            findings=render.check_layout(scene, layout) + captions.check(cues, frames / render.FPS),
        )
        (work / "result.json").write_text(result.model_dump_json(indent=2))
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            work.rename(final)
        except OSError:
            if not manifest.exists():
                raise
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _pad_audio(wav: Path, frames: int) -> None:
    """Match the narration to the exact video length so scenes never drift apart."""
    import numpy as np
    import soundfile as sf

    audio, rate = sf.read(wav, dtype="int16")
    want = round(frames / render.FPS * rate)
    sf.write(wav, np.pad(audio, (0, max(0, want - len(audio))))[:want], rate, subtype="PCM_16")


def assemble(board: Storyboard, results: list[SceneResult], size: tuple[int, int], out: Path) -> dict:
    """Build the export bundle and run technical QA on the real file."""
    if [s.id for s in board.scenes] != [r.scene_id for r in results]:
        raise ValueError("scene results do not match the storyboard order")
    out.mkdir(parents=True, exist_ok=True)
    cues, offset, marks = [], 0.0, []
    for scene, r in zip(board.scenes, results, strict=True):
        cues += [
            Cue(start=round(c.start + offset, 3), end=round(c.end + offset, 3), text=c.text) for c in r.cues
        ]
        if scene.kind != "chapter":
            marks.append((offset, r.seconds, "Recap" if scene.kind == "outro" else scene.title))
        offset += r.seconds
    (out / "captions.srt").write_text(captions.to_srt(cues))
    (out / "captions.vtt").write_text(captions.to_vtt(cues))
    dirs = [Path(r.directory) for r in results]
    master = out / "video.mp4"
    media.assemble(
        [d / "video.mp4" for d in dirs], [d / "voice.wav" for d in dirs], out / "captions.srt", master
    )
    facts, findings = media.verify(master, size, offset)
    findings += standard.check_file(float(facts.get("seconds", offset)))
    findings += (
        captions.check(cues, offset) + media.inspect(master) + [f for r in results for f in r.findings]
    )
    chapters = publish.chapter_marks(marks)
    (out / "chapters.txt").write_text("\n".join(chapters) + "\n")
    if listing := publish.youtube_text(board, chapters):
        (out / "youtube.txt").write_text(listing)
    (out / "storyboard.json").write_text(board.model_dump_json(indent=2))
    (out / "evidence.json").write_text(
        json.dumps(
            [{"scene": s.id, "evidence": [e.model_dump() for e in s.evidence]} for s in board.scenes],
            indent=2,
        )
    )
    report = {
        "video_sha256": sha256(master),
        "storyboard_sha256": board.digest(),
        "measured": facts,
        "findings": [f.model_dump(mode="json") for f in findings],
        "blocking": sum(f.severity == "blocking" for f in findings),
        "scene_keys": [r.key for r in results],
    }
    (out / "qa-report.json").write_text(json.dumps(report, indent=2))
    return report
