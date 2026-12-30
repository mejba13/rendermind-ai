"""Real Blender runs, kept tiny."""

import ast
import re
import subprocess
import threading
import time
from pathlib import Path

import pytest

from rendermind import media, planner, render
from rendermind.config import settings
from rendermind.schemas import Host, Tokens

pytestmark = pytest.mark.skipif(not settings.blender_path.exists(), reason="Blender is not installed")


def test_blender_smoke(cards, visual, tmp_path):
    scene = planner.card_scene(cards[0], visual, 2)
    layout = render.render(scene, 150, (320, 180), tmp_path, stills=[140])
    assert next(tmp_path.glob("still_*.jpg")).stat().st_size > 1000
    assert render.check_layout(scene, layout) == []


def test_layout_check_catches_small_and_overlapping_text(cards, visual):
    scene = planner.card_scene(cards[0], visual, 2)

    def problems(size, second):
        texts = [
            {"text": "One", "box": [0.1, 0.5, 0.3, 0.6], "size": size, "visual": False},
            {"text": "Two", "box": second, "size": 0.3, "visual": False},
        ]
        return [
            f.message
            for f in render.check_layout(scene, {"texts": texts, "visual_area": [0.5, 0.1, 0.9, 0.9]})
        ]

    assert problems(render.MIN_TEXT, [0.1, 0.7, 0.3, 0.8]) == []
    assert "too small" in problems(render.MIN_TEXT - 0.01, [0.1, 0.7, 0.3, 0.8])[0]
    assert "overlap" in problems(0.3, [0.2, 0.55, 0.4, 0.7])[0]


def test_layout_check_catches_clipped_text(cards, visual, tmp_path):
    scene = planner.card_scene(cards[0], visual, 2)
    text = {"text": "x", "box": [-0.1, 0.5, 0.4, 0.6], "size": 0.4, "visual": False}
    assert render.check_layout(scene, {"texts": [text], "visual_area": [0.5, 0.1, 0.9, 0.9]})


def test_stop_ends_blender_quickly(cards, visual, tmp_path):
    stop = threading.Event()
    threading.Timer(3, stop.set).start()
    started = time.monotonic()
    with pytest.raises(render.RenderStopped):
        render.render(planner.card_scene(cards[0], visual, 2), 5000, (1920, 1080), tmp_path, stop=stop)
    assert time.monotonic() - started < 10


def test_host_scene_has_no_layout_problems(cards, visual, tmp_path):
    host = Host(name="Ada Teacher", role="AI Engineer")
    scene = planner.card_scene(cards[0], visual, 2).model_copy(update={"host": host})
    layout = render.render(
        scene, 150, (320, 180), tmp_path, stills=[140], mouth=[[0, 0, 0.6, 0], [1, 1, 0.2, 0]]
    )
    assert "Ada Teacher" in [t["text"] for t in layout["texts"]]
    assert render.check_layout(scene, layout) == []


def test_a_hidden_word_does_not_block_the_video(cards, tmp_path):
    scene = planner.card_scene(cards[0], Tokens(tokens=["The", "cat", "sat"], hidden_index=2), None)
    assert render.check_layout(scene, render.render(scene, 300, (320, 180), tmp_path, stills=[285])) == []


def test_animated_mejba_has_safe_branding(cards, visual, tmp_path):
    host = Host(name="Engr Mejba Ahmed", role="AI Engineer")
    scene = planner.card_scene(cards[0], visual, 2).model_copy(update={"host": host})
    layout = render.render(
        scene,
        150,
        (960, 540),
        tmp_path,
        stills=[1, 140],
        mouth=[[0, 0, 0.6, 0], [4.5, 1, 0.2, 0]],
    )
    assert len(list(tmp_path.glob("still_*.jpg"))) == 2
    assert {"Engr Mejba Ahmed", "AI Engineer & Software Engineer", "https://www.mejba.me/"} <= {
        t["text"] for t in layout["texts"]
    }
    assert render.check_layout(scene, layout) == []


def test_only_the_ending_fades_to_black(tmp_path):
    white = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=64x36:r=30", "-frames:v", "30"]
    subprocess.run([*white, str(tmp_path / "f_%04d.jpg")], check=True)

    def ends(closing):
        out = tmp_path / f"{closing}.mp4"
        media.encode_scene(tmp_path, 30, out, closing=closing)
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
            capture_output=True,
            check=True,
        ).stdout
        return raw[0], raw[-1]

    first, last = ends(False)
    assert first > 240 and last > 240
    first, last = ends(True)
    assert first > 240 and last < 40


def test_videos_use_the_studio_colours():
    """The template runs inside Blender and cannot be imported, so its table is read as text."""
    styles = (Path(__file__).parents[2] / "frontend" / "app" / "globals.css").read_text()
    studio = dict(re.findall(r"--color-(\w+): (#[0-9a-f]{6});", styles))
    table = re.search(r"BRAND = (\{.*?\n\})", render.TEMPLATE.read_text(), re.DOTALL)
    video = ast.literal_eval(table[1])
    assert video.pop("edge")
    assert len(video) == 9 and video == {name: studio[name] for name in video}
