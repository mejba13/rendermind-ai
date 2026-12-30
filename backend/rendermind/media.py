"""FFmpeg composition and FFprobe verification."""

import json
import re
import subprocess
from pathlib import Path

from .policy import child_env
from .render import FPS
from .schemas import Finding


class MediaError(RuntimeError):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(cmd, capture_output=True, text=True, env=child_env(), check=False)  # noqa: S603
    if result.returncode != 0:
        raise MediaError(f"{cmd[0]} exit {result.returncode}: {result.stderr[-1200:]}")
    return result


def encode_scene(frames_dir: Path, frames: int, out: Path, *, closing: bool = False) -> None:
    """A scene opens on its title with a clean cut. A fade from black would leave the first frame blank."""
    fade = 0.5
    ending = f"fade=out:st={frames / FPS - fade}:d={fade}:color=0x05060f," if closing else ""
    part = out.with_suffix(".part.mp4")
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-framerate",
            str(FPS),
            "-i",
            str(frames_dir / "f_%04d.jpg"),
            "-vf",
            f"{ending}scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-g",
            str(FPS * 2),
            "-video_track_timescale",
            "15360",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-color_range",
            "tv",
            str(part),
        ]
    )
    part.replace(out)


LOUDNESS = "loudnorm=I=-14:TP=-1.5:LRA=11"  # what YouTube plays at, so it does not change the sound


def _levelling(listing: Path) -> str:
    """Measure the whole narration first. One pass guesses, and a short video ends up too quiet."""
    log = _run(
        ["ffmpeg", "-hide_banner", "-nostats", "-f", "concat", "-safe", "0", "-i", str(listing)]
        + ["-af", f"{LOUDNESS}:print_format=json", "-f", "null", "-"]
    ).stderr
    found = json.loads(log[log.rindex("{") : log.rindex("}") + 1])
    if "inf" in found["input_i"]:
        return LOUDNESS  # silence has no loudness to correct; the silence check reports it
    names = {"I": "input_i", "TP": "input_tp", "LRA": "input_lra", "thresh": "input_thresh"}
    measured = ":".join(f"measured_{k}={found[v]}" for k, v in names.items())
    return f"{LOUDNESS}:{measured}:offset={found['target_offset']}:linear=true"


def assemble(videos: list[Path], wavs: list[Path], srt: Path, out: Path) -> None:
    """Join scenes without re-encoding video, level the narration and add a caption track."""
    work = out.parent
    lists = []
    for name, files in (("video", videos), ("audio", wavs)):
        listing = work / f"{name}.txt"
        listing.write_text("".join("file '" + str(f.resolve()).replace("'", "'\\''") + "'\n" for f in files))
        lists.append(listing)
    part = out.with_suffix(".part.mp4")
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lists[0]),
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lists[1]),
            "-i",
            str(srt),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-map",
            "2:s",
            "-c:v",
            "copy",
            "-af",
            _levelling(lists[1]),
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "aac",
            "-b:a",
            "384k",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-movflags",
            "+faststart",
            str(part),
        ]
    )
    part.replace(out)
    for listing in lists:
        listing.unlink()


def proxy(master: Path, out: Path) -> None:
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(master),
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-vf",
            "scale=1920:1080",
            "-c:v",
            "h264_videotoolbox",
            "-b:v",
            "12M",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(out),
        ]
    )


def probe(path: Path) -> dict:
    result = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    return json.loads(result.stdout)


def verify(path: Path, size: tuple[int, int], seconds: float) -> tuple[dict, list[Finding]]:
    """Check the real file, never the settings that were asked for."""
    info = probe(path)
    streams = {s["codec_type"]: s for s in info["streams"]}
    v, a = streams.get("video", {}), streams.get("audio", {})
    facts = {
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": v.get("avg_frame_rate"),
        "video_codec": v.get("codec_name"),
        "pixel_format": v.get("pix_fmt"),
        "audio_codec": a.get("codec_name"),
        "caption_codec": streams.get("subtitle", {}).get("codec_name"),
        "seconds": float(info["format"]["duration"]),
        "bytes": int(info["format"]["size"]),
    }
    expected = {
        "width": size[0],
        "height": size[1],
        "fps": f"{FPS}/1",
        "video_codec": "h264",
        "pixel_format": "yuv420p",
        "audio_codec": "aac",
        "caption_codec": "mov_text",
    }
    found = [
        Finding(rule="media", severity="blocking", message=f"{k} is {facts[k]}, expected {want}")
        for k, want in expected.items()
        if facts[k] != want
    ]
    if abs(facts["seconds"] - seconds) > 0.25:
        found.append(
            Finding(
                rule="media",
                severity="blocking",
                message=f"duration is {facts['seconds']:.2f}s, expected {seconds:.2f}s",
            )
        )
    return facts, found


def inspect(path: Path) -> list[Finding]:
    """Decode the whole file and look for black frames, long silence and clipping."""
    log = _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-vf",
            "scale=640:-2,blackdetect=d=0.2:pix_th=0.02",
            "-af",
            "silencedetect=n=-50dB:d=2.5,volumedetect",
            "-f",
            "null",
            "-",
        ]
    ).stderr
    found = []
    for m in re.finditer(r"black_start:([\d.]+)", log):
        found.append(
            Finding(rule="black-frames", severity="blocking", message="blank picture", timecode=float(m[1]))
        )
    for m in re.finditer(r"silence_start: ([\d.]+)", log):
        found.append(
            Finding(rule="silence", severity="warning", message="silence over 2.5s", timecode=float(m[1]))
        )
    peak = re.search(r"max_volume: (-?[\d.]+) dB", log)
    if not peak:
        found.append(Finding(rule="audio", severity="blocking", message="no audio level could be measured"))
    elif float(peak[1]) >= -0.1:
        found.append(Finding(rule="clipping", severity="blocking", message=f"audio peak is {peak[1]} dB"))
    return found
