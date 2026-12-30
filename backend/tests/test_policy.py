import json
import re
import stat
import subprocess
from pathlib import Path

import pytest

from rendermind import agents, policy
from rendermind.policy import Provider


@pytest.mark.parametrize(
    "provider",
    [Provider.OPENAI_API, Provider.ANTHROPIC_API, Provider.ELEVENLABS_API, Provider.HUGGINGFACE_API],
)
def test_paid_and_remote_providers_are_blocked(provider):
    with pytest.raises(policy.ProviderBlocked):
        policy.require(provider)


def _fake_cli(folder: Path, name: str, body: str) -> None:
    script = folder / name
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def test_api_keys_never_reach_a_real_child_process(tmp_path, monkeypatch):
    """Runs a stand-in CLI that dumps the environment it was given."""
    dump = tmp_path / "seen.txt"
    _fake_cli(
        tmp_path, "claude", f'env > "{dump}"\necho \'{{"authMethod":"claude.ai","structured_output":{{}}}}\''
    )
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CODEX_API_KEY", "ANTHROPIC_BASE_URL", "MY_SECRET"):
        monkeypatch.setenv(name, "leak-me")
    agents.ask_claude("hi", {})
    assert "leak-me" not in dump.read_text()


@pytest.mark.parametrize(
    ("name", "ask", "body"),
    [
        ("claude", agents.ask_claude, 'echo \'{"authMethod":"api_key"}\''),
        ("codex", agents.ask_codex, "echo 'Logged in using an API key'"),
    ],
)
def test_api_key_sign_in_is_refused(tmp_path, monkeypatch, name, ask, body):
    _fake_cli(tmp_path, name, body)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    with pytest.raises(agents.AgentUnavailable, match="signed in"):
        ask("hi", {})


def test_quota_error_stops_with_the_provider_message(tmp_path, monkeypatch):
    answer = json.dumps({"is_error": True, "result": "usage limit reached"})
    _fake_cli(
        tmp_path, "claude", f'[ "$1" = auth ] && echo \'{{"authMethod":"claude.ai"}}\' || echo \'{answer}\''
    )
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    with pytest.raises(agents.AgentUnavailable, match="usage limit reached"):
        agents.ask_claude("hi", {})


def test_no_paid_client_is_installed_or_imported():
    root = Path(policy.__file__).parent
    code = "\n".join(p.read_text() for p in root.rglob("*.py"))
    assert not re.search(r"^\s*(import|from)\s+(openai|anthropic|elevenlabs)\b", code, re.M)
    lock = (root.parent / "uv.lock").read_text()
    assert not re.search(r'^name = "(openai|anthropic|elevenlabs)"', lock, re.M)


def test_blender_sandbox_blocks_network_and_outside_writes(tmp_path):
    from rendermind.render import _profile

    outside = Path.home() / ".rendermind-sandbox-probe"
    run = ["/usr/bin/sandbox-exec", "-p", _profile(tmp_path)]
    assert subprocess.run([*run, "/usr/bin/touch", str(tmp_path / "ok")]).returncode == 0
    assert subprocess.run([*run, "/usr/bin/touch", str(outside)], capture_output=True).returncode != 0
    assert not outside.exists()
    net = subprocess.run([*run, "/usr/bin/nc", "-z", "-w", "2", "127.0.0.1", "55432"], capture_output=True)
    assert net.returncode != 0


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("API Error: 529 overloaded", agents.AgentBusy),
        ("connection reset by peer", agents.AgentBusy),
        ("429: usage limit reached, resets at 5pm", agents.AgentUnavailable),
        ("Please log in again. HTTP 503", agents.AgentUnavailable),
        ("something nobody has seen", agents.AgentUnavailable),
    ],
)
def test_only_passing_faults_are_worth_a_retry(message, kind):
    assert type(agents.failure(message)) is kind


def test_a_slow_cli_is_busy_and_not_signed_out(tmp_path, monkeypatch):
    _fake_cli(tmp_path, "claude", '[ "$1" = auth ] && echo \'{"authMethod":"claude.ai"}\' || exec sleep 5')
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setattr(agents.settings, "agent_timeout_s", 0.5)
    with pytest.raises(agents.AgentBusy, match="claude gave no answer in 0.5s"):
        agents.ask_claude("hi", {})


def test_readiness_names_the_cli_that_needs_a_person(tmp_path, monkeypatch):
    _fake_cli(tmp_path, "claude", 'echo \'{"authMethod":"claude.ai"}\'')
    _fake_cli(tmp_path, "codex", "echo 'Not logged in'")
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    state = agents.readiness()
    assert state[Provider.CLAUDE_CLI] is None
    assert "codex login" in state[Provider.CODEX_CLI]
