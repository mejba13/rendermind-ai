"""Adapters for the subscription CLIs. No API client exists in this codebase."""

import json
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from .config import ROOT, settings
from .policy import Provider, child_env, require


class AgentUnavailable(RuntimeError):
    """The CLI is missing, signed out or out of quota. A person has to act; nothing falls back."""


class AgentBusy(RuntimeError):
    """A slow answer or a passing provider fault. The same call may work in a moment."""


class AgentOutputInvalid(RuntimeError):
    pass


_PASSING = re.compile(
    r"\b(429|500|502|503|504|529)\b|overloaded|internal server error|connection (error|reset)|timed? ?out",
    re.I,
)
_NEEDS_PERSON = re.compile(r"usage limit|quota|sign(ed)? in|log ?in|unauthori[sz]ed|billing|credit", re.I)


def failure(message: str) -> RuntimeError:
    """Only faults known to pass are worth a retry. Limits and sign-in always wait for a person."""
    passing = _PASSING.search(message) and not _NEEDS_PERSON.search(message)
    return AgentBusy(message) if passing else AgentUnavailable(message)


class Attempt(BaseModel):
    provider: Provider
    model: str | None  # None means the CLI did not report it
    seconds: float
    output: dict[str, Any]
    usage: dict[str, Any] | None


def _run(
    cmd: list[str], prompt: str, cwd: str, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    timeout = timeout or settings.agent_timeout_s
    try:
        return subprocess.run(  # noqa: S603
            cmd,
            input=prompt,
            cwd=cwd,
            env=child_env(),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AgentUnavailable(f"{cmd[0]} is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        name = next(Path(c).name for c in cmd if Path(c).name in ("claude", "codex"))
        raise AgentBusy(f"{name} gave no answer in {timeout:g}s") from exc


def _claude_ready(cwd: str) -> None:
    auth = _run(["claude", "auth", "status"], "", cwd, 20)
    try:
        method = json.loads(auth.stdout).get("authMethod")
    except json.JSONDecodeError:
        method = None
    if method != "claude.ai":
        raise AgentUnavailable("Claude Code is not signed in with a subscription. Run: claude auth login")


def _codex_ready(cwd: str) -> None:
    status = _run(["codex", "login", "status"], "", cwd, 20)
    if "ChatGPT" not in status.stdout + status.stderr:
        raise AgentUnavailable("Codex is not signed in with ChatGPT. Run: codex login")


def readiness() -> dict[Provider, str | None]:
    """The problem each CLI has, or None when it is ready. Asks for sign-in state only, so it uses no quota."""

    def check(ready) -> str | None:  # type: ignore[no-untyped-def]
        with tempfile.TemporaryDirectory() as cwd:
            try:
                ready(cwd)
            except (AgentUnavailable, AgentBusy) as exc:
                return str(exc)
        return None

    with ThreadPoolExecutor(2) as pool:
        claude, codex = pool.map(check, (_claude_ready, _codex_ready))
    return {Provider.CLAUDE_CLI: claude, Provider.CODEX_CLI: codex}


def ask_claude(prompt: str, schema: dict[str, Any]) -> Attempt:
    require(Provider.CLAUDE_CLI)
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        _claude_ready(cwd)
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
        raise failure(f"claude exit {result.returncode}: {result.stderr[-400:]}") from exc
    if data.get("is_error"):
        raise failure(f"claude: {str(data.get('result'))[:400]}")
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


# Source text is untrusted, so the checker gets no tools: no shell, web, apps, plugins or personal config.
_CODEX_OFF = (
    "shell_tool", "unified_exec", "apps", "plugins", "browser_use", "browser_use_external", "computer_use",
    "in_app_browser", "image_generation", "view_image", "multi_agent", "hooks", "skill_search",
)  # fmt: skip
CODEX_FLAGS = [
    *("--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check", "-s", "read-only"),
    *("-c", 'web_search="disabled"'),
    *(part for name in _CODEX_OFF for part in ("--disable", name)),
]


def codex_profile() -> str:
    """Second layer: even if a tool came back, the process cannot read personal or project files."""
    home = Path.home()
    return (
        "(version 1)(allow default)"
        f"(deny file-read-data (subpath {json.dumps(str(home))}) (subpath {json.dumps(str(ROOT))}))"
        f"(allow file-read-data (subpath {json.dumps(str(home / '.codex'))})"
        f" (subpath {json.dumps(str(home / 'Library' / 'Keychains'))}))"
    )


def ask_codex(prompt: str, schema: dict[str, Any]) -> Attempt:
    require(Provider.CODEX_CLI)
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        _codex_ready(cwd)
        schema_file, answer = Path(cwd, "schema.json"), Path(cwd, "answer.json")
        schema_file.write_text(json.dumps(schema))
        result = _run(
            [
                *("/usr/bin/sandbox-exec", "-p", codex_profile(), "codex", "exec", *CODEX_FLAGS, "--json"),
                *("--output-schema", str(schema_file), "-o", str(answer), "-"),
            ],
            prompt,
            cwd,
        )
        if result.returncode != 0 or not answer.exists():
            raise failure(f"codex exit {result.returncode}: {(result.stdout + result.stderr)[-400:]}")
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
