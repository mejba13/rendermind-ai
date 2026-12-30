"""Real Blender runs, kept tiny."""

import threading
import time

import pytest

from rendermind import planner, render
from rendermind.config import settings
from rendermind.schemas import Host, Tokens

pytestmark = pytest.mark.skipif(not settings.blender_path.exists(), reason="Blender is not installed")


def test_blender_smoke(cards, visual, tmp_path):
    scene = planner.card_scene(cards[0], visual, 2)
    layout = render.render(scene, 150, (320, 180), tmp_path, stills=[140])
    assert next(tmp_path.glob("still_*.jpg")).stat().st_size > 1000
    assert render.check_layout(scene, layout) == []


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
