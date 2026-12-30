"""The video standard: length, words, opening and listing."""

import pytest
from pydantic import ValidationError

from rendermind import planner, publish, sources, standard
from rendermind.agents import Attempt
from rendermind.config import ROOT
from rendermind.policy import Provider
from rendermind.schemas import Host, Network, Package

from .conftest import EXPLANATION

GOOD = {
    "hook": "A model can score full marks on its training data and still fail on day one.",
    "promise": "Explain how a model learns, and how you check that it did",
    "takeaway": "Train on one set, test on another, and trust only the second score.",
    "thumbnail": "Never trust one score",
    "title": "Training data explained for beginners",
    "description": "Learn what training data is and why a model needs a separate test. " * 2,
    "tags": ["training data", "test data", "machine learning", "ai basics", "ai for beginners"],
}
REAL = ROOT / "sources" / "introduction-to-ai-76-flashcards.md"


def reply(output):
    return Attempt(provider=Provider.CLAUDE_CLI, model=None, seconds=0, output=output, usage=None)


def test_the_document_states_the_numbers_the_code_uses():
    text = (ROOT / "docs" / "VIDEO_STANDARD.md").read_text()
    few, many = standard.EXPLANATION["few"], standard.EXPLANATION["many"]
    for fact in (
        f"{standard.MIN_S // 60} to {standard.MAX_S // 60} minutes",
        f"{many[0]} to {many[1]} characters",
        f"{few[0]} to {few[1]} characters",
        f"at most {standard.SENTENCE_WORDS} words",
        f"at most {standard.THUMBNAIL_WORDS} words",
    ):
        assert fact in text, fact


def longest_board(cards, part=None):
    """The longest video the agents may write for these terms."""
    high = int(standard.explanation_range(len(cards))[1])
    package = Package(**GOOD).model_copy(update={"hook": "h" * 160, "takeaway": "t" * 160})
    host = Host(name="A Teacher With A Long Name", role="AI Engineer & Software Engineer")
    visuals = {c.number: Network(layers=[2, 2]) for c in cards}
    words = {c.number: "w" * high for c in cards}
    return planner.build_storyboard("AI Foundations", "d", cards, visuals, words, host, "", part, package)


def test_every_part_of_the_real_lesson_fits_the_standard():
    _, cards = sources.parse_cards(REAL)
    sizes = standard.plan_parts(cards)
    assert sum(sizes) == len(cards) and max(sizes) - min(sizes) <= 2
    start = 0
    for number, size in enumerate(sizes, 1):
        board = longest_board(cards[start : start + size], sources.Part(number, len(sizes)))
        assert standard.MIN_S <= standard.planned_seconds(board) <= standard.MAX_S
        start += size


@pytest.mark.parametrize("terms", [1, 2, 3, 4])
def test_a_small_lesson_is_one_video_of_the_right_length(terms):
    _, cards = sources.parse_cards(REAL)
    assert standard.plan_parts(cards[:terms]) == [terms]
    assert not [f for f in standard.check_board(longest_board(cards[:terms])) if f.rule == "video-length"]


@pytest.mark.parametrize(("seconds", "blocked"), [(59, 1), (60, 0), (300, 0), (301, 1)])
def test_the_finished_file_is_measured(seconds, blocked):
    found = standard.check_file(seconds)
    assert len(found) == blocked
    assert all(f.severity == "blocking" and f.rule == "video-length" for f in found)


def test_a_long_spoken_sentence_is_reported(cards, visual):
    words = {1: "word " * 30 + "end.", 2: EXPLANATION}
    board = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual}, words)
    assert [f.scene_id for f in standard.check_board(board) if f.rule == "writing"] == ["card-001"]


@pytest.mark.parametrize(
    ("change", "part"),
    [
        ({"hook": "Welcome to this lesson about training data and everything around it."}, "hook"),
        ({"thumbnail": "One two three four five six"}, "thumbnail"),
        ({"title": "Training data explained, part 3 of 16"}, "part number"),
        ({"description": GOOD["description"] + " https://example.com"}, "no links"),
    ],
)
def test_a_weak_package_is_sent_back(change, part):
    assert standard.package_problems(Package(**GOOD)) == []
    assert part in standard.package_problems(Package(**{**GOOD, **change}))[0]


def test_the_package_is_repaired_or_left_out(cards, monkeypatch):
    prompts = []
    bad = {"number": 1, "severity": "blocking", "kind": "wrong-fact", "problem": "Not true."}
    monkeypatch.setattr(planner, "ask_claude", lambda p, s: prompts.append(p) or reply(GOOD))
    reviews = [{"issues": [bad]}, {"issues": []}]
    monkeypatch.setattr(planner, "ask_codex", lambda p, s: reply(reviews.pop(0)))
    assert planner.plan_package("T", cards, lambda *a: None).hook == GOOD["hook"]
    assert "hook: Not true." in prompts[1]
    monkeypatch.setattr(planner, "ask_codex", lambda p, s: reply({"issues": [bad]}))
    assert planner.plan_package("T", cards, lambda *a: None) is None


def test_the_opening_starts_with_the_hook_and_the_hash_covers_it(cards, visual):
    plain = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual})
    assert "package" not in plain.model_dump(mode="json")
    full = planner.build_storyboard("T", "d", cards, {1: visual, 2: visual}, package=Package(**GOOD))
    assert full.scenes[0].narration.startswith(GOOD["hook"])
    assert full.scenes[0].body == GOOD["promise"] and full.scenes[-1].body == GOOD["takeaway"]
    other = full.model_copy(update={"package": Package(**{**GOOD, "thumbnail": "Other words"})})
    assert other.digest() != full.digest()


def test_an_explanation_of_the_wrong_length_goes_back(cards, monkeypatch):
    prompts, visual = [], {"type": "network", "layers": [2, 2]}

    def claude(prompt, schema):
        prompts.append(prompt)
        words = "x" * (900 if len(prompts) == 1 else 600)
        return reply({"choices": [{"number": n, "visual": visual, "explanation": words} for n in (1, 2)]})

    monkeypatch.setattr(planner, "ask_claude", claude)
    planner.plan_visuals(cards, lambda *a: None)
    assert "card 1: explanation has 900 characters, write 480 to 800" in prompts[1]


def test_youtube_text_has_chapters_and_says_that_ai_was_used(cards, visual):
    marks = publish.chapter_marks(
        [(0, 20, "Intro"), (20, 6, "Divider"), (26, 40, "Term 1"), (66, 15, "Recap")]
    )
    assert marks == ["00:00 Intro", "00:26 Term 1", "01:06 Recap"]
    board = planner.build_storyboard(
        "T", "d", cards, {1: visual, 2: visual}, part=sources.Part(2, 3), package=Package(**GOOD)
    )
    text = publish.youtube_text(board, marks)
    assert f"{GOOD['title']} | Part 2 of 3" in text and "AI voice" in text and "01:06 Recap" in text
    assert publish.youtube_text(board.model_copy(update={"package": None}), marks) is None


def test_package_refuses_markup_and_long_words():
    for change in ({"thumbnail": "x" * 40}, {"hook": "two\nlines " * 8}, {"tags": ["one"]}):
        with pytest.raises(ValidationError):
            Package(**{**GOOD, **change})
