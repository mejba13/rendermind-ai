"""Adapters for the subscription CLIs. No API client exists in this codebase."""

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from .config import settings
from .policy import Provider, child_env, require


class AgentUnavailable(RuntimeError):
    """The CLI is missing, signed out or out of quota. A person has to act; nothing falls back."""


class AgentOutputInvalid(RuntimeError):
    pass


class Attempt(BaseModel):
    provider: Provider
    model: str | None  # None means the CLI did not report it
    seconds: float
    output: dict[str, Any]
    usage: dict[str, Any] | None


def _run(cmd: list[str], prompt: str, cwd: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603
            cmd,
            input=prompt,
            cwd=cwd,
            env=child_env(),
            capture_output=True,
            text=True,
            timeout=settings.agent_timeout_s,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AgentUnavailable(f"{cmd[0]} is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise AgentUnavailable(f"{cmd[0]} gave no answer in {settings.agent_timeout_s}s") from exc


def ask_claude(prompt: str, schema: dict[str, Any]) -> Attempt:
    require(Provider.CLAUDE_CLI)
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        auth = _run(["claude", "auth", "status"], "", cwd)
        try:
            method = json.loads(auth.stdout).get("authMethod")
        except json.JSONDecodeError:
            method = None
        if method != "claude.ai":
            raise AgentUnavailable("Claude Code is not signed in with a subscription. Run: claude auth login")
        result = _run(
            [
                "claude",
                "-p",
                "--output-format",
                "json",
                "--json-schema",
                json.dumps(schema),
                "--tools",
                "",
                "--strict-mcp-config",
                "--no-session-persistence",
            ],
            prompt,
            cwd,
        )
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AgentUnavailable(f"claude exit {result.returncode}: {result.stderr[-400:]}") from exc
    if data.get("is_error"):
        raise AgentUnavailable(f"claude: {str(data.get('result'))[:400]}")
    output = data.get("structured_output")
    if not isinstance(output, dict):
        raise AgentOutputInvalid("claude returned no structured output")
    return Attempt(
        provider=Provider.CLAUDE_CLI,
        model=next(iter(data.get("modelUsage") or {}), None),
        seconds=time.monotonic() - started,
        output=output,
        usage=data.get("usage"),
    )


def ask_codex(prompt: str, schema: dict[str, Any]) -> Attempt:
    require(Provider.CODEX_CLI)
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        status = _run(["codex", "login", "status"], "", cwd)
        if "ChatGPT" not in status.stdout + status.stderr:
            raise AgentUnavailable("Codex is not signed in with ChatGPT. Run: codex login")
        schema_file, answer = Path(cwd, "schema.json"), Path(cwd, "answer.json")
        schema_file.write_text(json.dumps(schema))
        result = _run(
            [
                "codex",
                "exec",
                "--skip-git-repo-check",
                "--ephemeral",
                "-s",
                "read-only",
                "--json",
                "--output-schema",
                str(schema_file),
                "-o",
                str(answer),
                "-",
            ],
            prompt,
            cwd,
        )
        if result.returncode != 0 or not answer.exists():
            raise AgentUnavailable(
                f"codex exit {result.returncode}: {(result.stdout + result.stderr)[-400:]}"
            )
        raw = answer.read_text()
    try:
        output = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AgentOutputInvalid("codex returned text that is not JSON") from exc
    usage = None
    for line in result.stdout.splitlines():
        if '"turn.completed"' in line:
            usage = json.loads(line).get("usage")
    return Attempt(
        provider=Provider.CODEX_CLI,
        model=None,
        seconds=time.monotonic() - started,
        output=output,
        usage=usage,
    )
