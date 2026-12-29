import pytest
from pydantic import ValidationError

from rendermind import captions, planner, produce, render, sources, voice
from rendermind.agents import AgentOutputInvalid, Attempt
from rendermind.policy import Provider
from rendermind.schemas import Cue, Hub, Tokens

from .conftest import SOURCE


def attempt(output):
    return Attempt(provider=Provider.CLAUDE_CLI, model=None, seconds=0, output=output, usage=None)


def test_source_keeps_line_evidence(tmp_path):
    path = tmp_path / "s.md"
    path.write_text(SOURCE)
    digest, cards = sources.parse_cards(path)
    assert [c.number for c in cards] == [1, 2, 3]
    assert cards[2].chapter_title == "More"
    assert SOURCE.splitlines()[cards[2].evidence.line - 1] == cards[2].evidence.quote
    assert cards[0].evidence.source_sha256 == digest


@pytest.mark.parametrize(
    "data", [b"no cards here", b"\xff\xfe\x00", b"1. **A** \xe2\x80\x94 x\n1. **B** \xe2\x80\x94 y"]
)
def test_bad_sources_fail_clearly(tmp_path, data):
    path = tmp_path / "s.md"
    path.write_bytes(data)
    with pytest.raises(sources.SourceError):
        sources.parse_cards(path)


def test_real_source_has_all_76_terms():
    from rendermind.config import ROOT

    _, cards = sources.parse_cards(ROOT / "sources" / "introduction-to-ai-76-flashcards.md")
    assert sorted(c.number for c in cards) == list(range(1, 77))
    for card in cards:
        cues = voice.split_cues(f"{planner.spoken_term(card.term)}. {card.definition}")
        assert all(len(line) <= 48 for c in cues for line in captions.wrap(c).splitlines()), cues


def test_visual_schema_rejects_bad_agent_output():
    with pytest.raises(ValidationError):
        Tokens(tokens=["a", "b", "c"], hidden_index=5)
    with pytest.raises(ValidationError):
        Hub(centre="x" * 40, spokes=["a", "b"])


def test_planner_retries_then_gives_up(cards, monkeypatch):
    calls = []
    monkeypatch.setattr(planner, "ask_claude", lambda p, s: calls.append(p) or attempt({"choices": []}))
    with pytest.raises(AgentOutputInvalid):
        planner.plan_visuals(cards, lambda *a: None)
    assert len(calls) == planner.MAX_TRIES
    assert "must cover exactly" in calls[1]


def test_repair_loop_only_replans_criticised_cards(cards, monkeypatch):
    planned, reviews = [], iter([[{"number": 2, "severity": "blocking", "problem": "wrong"}], []])

    def claude(prompt, schema):
        numbers = [c.number for c in cards] if not planned else [2]
        planned.append(numbers)
        kind = (
            {"type": "network", "layers": [2, 2]}
            if len(planned) == 1
            else {"type": "network", "layers": [3, 3]}
        )
        return attempt({"choices": [{"number": n, "visual": kind} for n in numbers]})

    monkeypatch.setattr(planner, "ask_claude", claude)
    monkeypatch.setattr(planner, "ask_codex", lambda p, s: attempt({"issues": next(reviews)}))
    scenes, findings = planner.plan_chapter(cards, 2, lambda *a: None)
    assert planned == [[1, 2], [2]]
    assert findings == []
    assert [s.visual.layers for s in scenes] == [[2, 2], [3, 3]]


def test_source_fidelity_gate_catches_changed_words(cards, visual):
    board = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual})
    assert planner.check_storyboard(board, cards) == []
    changed = [
        s.model_copy(update={"body": "Something else."}) if s.id == "card-001" else s for s in board.scenes
    ]
    findings = planner.check_storyboard(board.model_copy(update={"scenes": changed}), cards)
    assert [(f.rule, f.severity) for f in findings] == [("source-fidelity", "blocking")]


def test_caption_checks_and_formats():
    good = [Cue(start=0.5, end=1.25, text="Hello."), Cue(start=1.3, end=2, text="World.")]
    assert captions.check(good, 2) == []
    assert "00:00:00,500 --> 00:00:01,250" in captions.to_srt(good)
    assert captions.to_vtt(good).startswith("WEBVTT\n\n00:00:00.500")
    assert captions.check([good[0], Cue(start=1, end=3, text="x")], 2)


def test_scene_key_changes_only_with_the_scene(cards, visual):
    a = planner.card_scene(cards[0], visual, 2)
    assert produce.scene_key(a, render.MASTER) == produce.scene_key(a.model_copy(), render.MASTER)
    assert produce.scene_key(a, render.MASTER) != produce.scene_key(a, render.PREVIEW)
    b = a.model_copy(update={"narration": "Different."})
    assert produce.scene_key(a, render.MASTER) != produce.scene_key(b, render.MASTER)
