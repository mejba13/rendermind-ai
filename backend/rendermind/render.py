"""Runs the trusted Blender template in a sandbox: no network, writes only to the job folder."""

import json
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path

from .config import settings
from .policy import Provider, child_env, require
from .schemas import Finding, Scene

FPS = 30
MASTER, PREVIEW = (3840, 2160), (1920, 1080)
TEMPLATE = Path(__file__).parent / "blender" / "scene.py"
PRESENTER = TEMPLATE.with_name("presenter.py")
FONTS = {w.lower(): TEMPLATE.parent / "fonts" / f"GoogleSans-{w}.ttf" for w in ("Medium", "SemiBold", "Bold")}
# Font size in scene units. 0.17 is about 21 pixels in a 1080p video.
MIN_TEXT = 0.17
SAFE = 0.03  # part of the frame that text keeps clear on every side


class RenderError(RuntimeError):
    pass


class RenderStopped(RuntimeError):
    """The person cancelled, or the worker is shutting down."""


def _profile(job: Path) -> str:
    # Metal needs its shader cache, which lives in the per-user cache folder outside /Users.
    return (
        "(version 1)(allow default)(deny network*)"
        '(deny file-write* (subpath "/Users") (subpath "/Applications") (subpath "/Volumes"))'
        f"(allow file-write* (subpath {json.dumps(str(job.resolve()))}))"
    )


def render(
    scene: Scene,
    frames: int,
    size: tuple[int, int],
    job: Path,
    *,
    stills: list[int] | None = None,
    on_frame: Callable[[int], None] | None = None,
    stop: threading.Event | None = None,
    mouth: list[list[float]] | None = None,
) -> dict:
    """Render frames (or named stills) into `job` and return the measured layout."""
    require(Provider.BLENDER_LOCAL)
    if not settings.blender_path.exists():
        raise RenderError(f"Blender not found at {settings.blender_path}. Set RENDERMIND_BLENDER_PATH")
    job.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(job).free < settings.min_free_gb * 1e9:
        raise RenderError(f"less than {settings.min_free_gb} GB of disk is free")
    spec = {
        "scene": scene.model_dump(mode="json"),
        "frames": frames,
        "fps": FPS,
        "width": size[0],
        "height": size[1],
        "samples": settings.render_samples,
        "fonts": {name: str(path) for name, path in FONTS.items()},
        "out": str(job.resolve()),
        "stills": stills,
        "mouth": mouth or [],
    }
    job_file = job / "job.json"
    job_file.write_text(json.dumps(spec))
    log = job / "blender.log"
    cmd = [
        "/usr/bin/sandbox-exec",
        "-p",
        _profile(job),
        str(settings.blender_path),
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(TEMPLATE),
        "--",
        str(job_file.resolve()),
    ]
    with tempfile.TemporaryDirectory() as cwd, log.open("w") as sink:
        proc = subprocess.Popen(cmd, cwd=cwd, env=child_env(), stdout=sink, stderr=subprocess.STDOUT)  # noqa: S603
        waited = 0
        try:
            while True:
                try:
                    code = proc.wait(timeout=2)
                    break
                except subprocess.TimeoutExpired:
                    waited += 2
                    if stop and stop.is_set():
                        raise RenderStopped(scene.id) from None
                    if on_frame:
                        on_frame(sum(1 for _ in job.glob("f_*.jpg")))
                    if waited > settings.render_timeout_s:
                        raise RenderError(f"{scene.id}: render passed {settings.render_timeout_s}s") from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if code != 0:
        raise RenderError(f"{scene.id}: Blender exit {code}\n{log.read_text()[-1500:]}")
    if not stills and (made := sum(1 for _ in job.glob("f_*.jpg"))) != frames:
        raise RenderError(f"{scene.id}: {made} of {frames} frames rendered")
    return json.loads((job / "layout.json").read_text())


def check_layout(scene: Scene, layout: dict) -> list[Finding]:
    found = []

    def block(message: str) -> None:
        found.append(Finding(rule="layout", severity="blocking", message=message, scene_id=scene.id))

    area = layout["visual_area"]
    for t in layout["texts"]:
        x0, y0, x1, y1 = t["box"]
        if x0 < SAFE or y0 < SAFE or x1 > 1 - SAFE or y1 > 1 - SAFE:
            block(f"text leaves the safe area: {t['text'][:40]!r}")
        if t["size"] < MIN_TEXT:
            block(f"text is too small to read: {t['text'][:40]!r}")
        if not t["visual"] and x0 < area[2] and x1 > area[0] and y0 < area[3] and y1 > area[1]:
            block(f"the visual overlaps the text: {t['text'][:40]!r}")
    for i, one in enumerate(layout["texts"]):
        for other in layout["texts"][i + 1 :]:
            a, b = one["box"], other["box"]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                block(f"two texts overlap: {one['text'][:30]!r} and {other['text'][:30]!r}")
    if min(area[:2]) < 0 or max(area[2:]) > 1:
        block("the visual leaves the frame")
    return found
