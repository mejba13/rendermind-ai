from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from rendermind import captions, planner, produce, render, sources, store, voice
from rendermind.agents import AgentBusy, AgentOutputInvalid, AgentUnavailable, Attempt
from rendermind.policy import Provider
from rendermind.schemas import Cue, Host, Hub, Tokens

from .conftest import EXPLANATION, SOURCE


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
        return attempt(
            {
                "choices": [
                    {
                        "number": n,
                        "visual": kind,
                        "explanation": "A plain example that a beginner can picture at once. " * 12,
                    }
                    for n in numbers
                ]
            }
        )

    monkeypatch.setattr(planner, "ask_claude", claude)
    monkeypatch.setattr(planner, "ask_codex", lambda p, s: attempt({"issues": next(reviews)}))
    scenes, findings = planner.plan_chapter(cards, 2, lambda *a: None)
    assert planned == [[1, 2], [2]]
    assert findings == []
    assert [s.visual.layers for s in scenes] == [[2, 2], [3, 3]]


def test_source_fidelity_gate_catches_changed_words(cards, visual):
    long = dict.fromkeys((1, 2), f"{EXPLANATION} {EXPLANATION}")
    board = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual}, long)
    assert [f.severity for f in planner.check_storyboard(board, cards)] == ["warning"]
    changed = [
        s.model_copy(update={"body": "Something else."}) if s.id == "card-001" else s for s in board.scenes
    ]
    findings = planner.check_storyboard(board.model_copy(update={"scenes": changed}), cards)
    assert [f.rule for f in findings if f.severity == "blocking"] == ["source-fidelity"]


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


def test_host_and_explanations_reach_every_scene(cards, visual):
    host = Host(name="Ada Teacher", role="AI Engineer")
    words = {1: "It is like sorting socks by colour before you fold them.", 2: ""}
    plain = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual})
    board = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual}, words, host, "Aida Teacher")
    assert all(s.host == host for s in board.scenes)
    assert "I am Aida Teacher, an AI Engineer" in board.scenes[0].narration
    card = next(s for s in board.scenes if s.id == "card-001")
    assert card.narration.endswith(words[1])
    assert words[1] not in card.body
    assert board.digest() != plain.digest()
    assert any("explanations" in f.message for f in planner.check_storyboard(board, cards))


def test_mouth_opens_on_vowels_and_closes_on_m_and_in_pauses():
    def sound(p, start, end):
        return SimpleNamespace(phoneme=p, start=start, end=end)

    track = voice.mouth_track(
        [sound("m", 0, 0.1), sound("ˈ", 0.1, 0.1), sound("ɑ", 0.1, 0.3), sound("m", 0.9, 1)]
    )
    at = {t: shape for t, *shape in track}
    assert at[round(voice.LEAD_S + 0.05, 3)][0] == 0
    assert at[round(voice.LEAD_S + 0.2, 3)][0] > 0.6
    assert at[round(voice.LEAD_S + 0.35, 3)] == list(voice.REST)
    assert [k[0] for k in track] == sorted(k[0] for k in track)


def test_a_busy_agent_is_called_again_and_every_failure_is_recorded(cards, monkeypatch):
    answers = [AgentBusy("529"), AgentBusy("529"), attempt({"issues": []})]
    seen = []

    def codex(prompt, schema):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(planner, "WAITS_S", (0, 0))
    monkeypatch.setattr(planner, "ask_codex", codex)
    assert planner.review_scenes([], [], lambda role, a, outcome: seen.append(outcome)) == []
    assert seen == ["failed: 529", "failed: 529", "valid"]


def test_a_signed_out_agent_is_not_called_again(cards, monkeypatch):
    calls = []

    def codex(prompt, schema):
        calls.append(1)
        raise AgentUnavailable("signed out")

    monkeypatch.setattr(planner, "ask_codex", codex)
    with pytest.raises(AgentUnavailable):
        planner.review_scenes([], [], lambda *a: None)
    assert len(calls) == 1


def test_a_split_lesson_keeps_every_card_word_for_word(tmp_path):
    from rendermind.config import ROOT

    whole = ROOT / "sources" / "introduction-to-ai-76-flashcards.md"
    _, cards = sources.parse_cards(whole)
    files = sources.split(whole.read_text(), [10] * 7 + [6])
    assert len(files) == 8
    seen = []
    for number, text in enumerate(files, 1):
        path = tmp_path / f"{number}.md"
        path.write_text(text)
        assert sources.part_of(path) == sources.Part(number, 8)
        seen.append(sources.parse_cards(path)[1])
    assert [len(part) for part in seen] == [10] * 7 + [6]
    # The origin must survive too, or the warning that a person must check the definitions is lost.
    kept = [(c.number, c.term, c.definition, c.chapter, c.chapter_title, c.evidence.origin) for c in cards]
    got = [
        (c.number, c.term, c.definition, c.chapter, c.chapter_title, c.evidence.origin)
        for part in seen
        for c in part
    ]
    assert got == kept
    assert sources.split(files[1], [5, 5])[0].count("Series:") == 1


def test_a_part_does_not_claim_to_be_the_whole_lesson(cards, visual):
    visuals = {1: visual, 2: visual}
    board = planner.build_storyboard("T", "d", cards, visuals, part=sources.Part(2, 8))
    words = " ".join(f"{s.kicker} {s.title} {s.narration}" for s in board.scenes)
    assert "Part 2 of 8" in words and "Part 3 continues" in words
    assert "Term 1 of" not in words and "vocabulary" not in words
    last = planner.build_storyboard("T", "d", cards, visuals, part=sources.Part(8, 8))
    assert "continues" not in last.scenes[-1].narration


def test_a_new_font_makes_new_pictures(cards, visual, monkeypatch, tmp_path):
    scene = planner.card_scene(cards[0], visual, 2)
    before = produce.scene_key(scene, render.MASTER)
    other = tmp_path / "other.ttf"
    other.write_bytes(b"x")
    monkeypatch.setattr(render, "FONTS", {"bold": other})
    assert produce.scene_key(scene, render.MASTER) != before


@pytest.mark.parametrize(
    ("intro", "cards", "message"),
    [("", sources.MAX_PARTS + 1, "The limit is"), ("x" * 1_000_000, 20, "too long to repeat")],
)
def test_a_series_cannot_grow_without_a_limit(intro, cards, message):
    text = intro + "\n" + "\n".join(f"{n}. **T{n}** — Meaning." for n in range(1, cards + 1))
    with pytest.raises(sources.SourceError, match=message):
        sources.split(text, [1] * cards)


def test_a_series_renders_part_one_first():
    now = datetime.now(UTC)
    parts = [
        SimpleNamespace(title=f"Mini, part {n} of 12", created_at=now - timedelta(milliseconds=n - 1))
        for n in range(1, 13)
    ]
    older = SimpleNamespace(title="Older lesson", created_at=now - timedelta(minutes=1))
    order = sorted([*reversed(parts), older], key=store.render_rank)
    assert [p.title for p in order] == [older.title, *(p.title for p in parts)]
