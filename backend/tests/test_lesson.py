"""The lesson editor. Agents are replaced; the checks around them are real."""

import asyncio

import httpx
import pytest

from rendermind import lesson, sources
from rendermind.agents import AgentOutputInvalid, AgentUnavailable, Attempt
from rendermind.api import app
from rendermind.policy import Provider

TEXT = """Neural nets are fun! Subscribe now.
A neuron adds up its inputs and passes the
result on. Weights decide how strongly each input counts."""
AUTH = {"Authorization": f"Bearer {'t' * 40}"}


def term(name, quote, definition="A plain sentence that explains the idea."):
    return {"term": name, "definition": definition, "quote": quote}


NEURON = term("Neuron", "A neuron adds up its inputs and passes the result on.")
WEIGHT = term("Weight", "Weights decide how strongly each input counts.")


def answer(*terms, left_out=""):
    chapters = [{"title": "Basics", "terms": list(terms)}] if terms else []
    return {"title": "Neural nets", "audience": "Beginners", "left_out": left_out, "chapters": chapters}


@pytest.fixture
def agents(monkeypatch):
    """Queued answers: `edit` for the lesson editor, `check` for the fact checker."""
    queue = {"edit": [], "check": [], "prompts": []}

    def reply(kind, provider):
        def ask(prompt, schema):
            queue["prompts"].append(prompt)
            output = queue[kind].pop(0)
            if isinstance(output, Exception):
                raise output
            return Attempt(provider=provider, model=None, seconds=0, output=output, usage=None)

        return ask

    monkeypatch.setattr(lesson, "ask_claude", reply("edit", Provider.CLAUDE_CLI))
    monkeypatch.setattr(lesson, "ask_codex", reply("check", Provider.CODEX_CLI))
    return queue


def run():
    return lesson.organise(TEXT, lambda *_: None)


def issue(number, severity="blocking"):
    return {"number": number, "severity": severity, "problem": "not right"}


def test_pasted_text_becomes_a_lesson_the_studio_can_read(agents, tmp_path):
    agents["edit"] = [answer(NEURON, WEIGHT, left_out="An advert.")]
    agents["check"] = [{"issues": [issue(2, "warning")]}]
    result = run()
    file = tmp_path / "lesson.md"
    file.write_text(result["text"])
    _, cards = sources.parse_cards(file)
    assert [(c.number, c.term, c.chapter_title) for c in cards] == [
        (1, "Neuron", "Basics"),
        (2, "Weight", "Basics"),
    ]
    assert {c.evidence.origin for c in cards} == {"supplementary"}
    assert result["notes"] == ["Weight: not right", "An advert."]
    parts = sources.split(result["text"], [1, 1])
    assert NEURON["quote"] in parts[0] and WEIGHT["quote"] in parts[1]


def test_an_invented_quote_is_sent_back(agents):
    agents["edit"] = [answer(term("Neuron", "This is not in the text at all.")), answer(NEURON)]
    agents["check"] = [{"issues": []}]
    assert "**Neuron**" in run()["text"]
    assert "the quote is not in the text" in agents["prompts"][1]


def test_an_editor_that_keeps_inventing_is_stopped(agents):
    agents["edit"] = [answer(term("Neuron", "This is not in the text at all."))] * 3
    with pytest.raises(AgentOutputInvalid):
        run()


def test_a_wrong_term_is_fixed_once_and_then_removed(agents):
    agents["edit"] = [answer(NEURON, WEIGHT), answer(NEURON, WEIGHT)]
    agents["check"] = [{"issues": [issue(2)]}, {"issues": [issue(2)]}]
    result = run()
    assert "Weight" not in result["text"] and "**Neuron**" in result["text"]
    assert result["notes"] == ["Weight: removed. not right"]


def test_text_without_a_lesson_says_why(agents):
    agents["edit"] = [answer(left_out="Only adverts.")]
    with pytest.raises(lesson.LessonError, match="Only adverts"):
        run()


async def test_the_studio_can_follow_the_work(agents):
    agents["edit"] = [answer(NEURON), AgentUnavailable("Claude Code is not signed in")]
    agents["check"] = [{"issues": []}]
    transport = httpx.ASGITransport(app=app)

    async def result(client):
        made = await client.post("/api/lessons", json={"text": TEXT})
        assert made.status_code == 202
        async with asyncio.timeout(5):
            while (draft := (await client.get(f"/api/lessons/{made.json()['id']}")).json())[
                "state"
            ] == "working":
                await asyncio.sleep(0.01)
        return draft

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as guest:
        assert (await guest.post("/api/lessons", json={"text": TEXT})).status_code == 401
    async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=AUTH) as client:
        assert (await client.post("/api/lessons", json={"text": "short"})).status_code == 422
        assert (await client.post("/api/lessons", json={"text": "x" * 30_001})).status_code == 422
        assert (await result(client))["result"]["title"] == "Neural nets"
        failed = await result(client)
        assert failed["state"] == "failed" and "not signed in" in failed["error"]
