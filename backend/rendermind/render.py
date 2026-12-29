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
    font = settings.blender_path.parents[1] / "Resources"
    font = next(font.glob("*/datafiles/fonts/Inter.woff2"))
    spec = {
        "scene": scene.model_dump(mode="json"),
        "frames": frames,
        "fps": FPS,
        "width": size[0],
        "height": size[1],
        "samples": settings.render_samples,
        "font": str(font),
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
        if x0 < 0.02 or y0 < 0.02 or x1 > 0.98 or y1 > 0.98:
            block(f"text leaves the safe area: {t['text'][:40]!r}")
        if t["size"] < 0.15:
            block(f"text is too small to read: {t['text'][:40]!r}")
        if not t["visual"] and x0 < area[2] and x1 > area[0] and y0 < area[3] and y1 > area[1]:
            block(f"the visual overlaps the text: {t['text'][:40]!r}")
    if min(area[:2]) < 0 or max(area[2:]) > 1:
        block("the visual leaves the frame")
    return found
