"""Central provider policy. Every agent, worker and adapter goes through this module."""

import os
from collections.abc import Mapping
from enum import StrEnum


class Provider(StrEnum):
    CLAUDE_CLI = "claude_cli"
    CODEX_CLI = "codex_cli"
    KOKORO_LOCAL = "kokoro_local"
    BLENDER_LOCAL = "blender_local"
    OPENAI_API = "openai_api"
    ANTHROPIC_API = "anthropic_api"
    ELEVENLABS_API = "elevenlabs_api"
    HUGGINGFACE_API = "huggingface_api"


ALLOWED = frozenset({Provider.CLAUDE_CLI, Provider.CODEX_CLI, Provider.KOKORO_LOCAL, Provider.BLENDER_LOCAL})

# An allowlist, not a blocklist: a paid key under any name never reaches a child process.
_ENV_ALLOWLIST = ("HOME", "PATH", "USER", "LOGNAME", "LANG", "TMPDIR", "SHELL")


class ProviderBlocked(RuntimeError):
    pass


def require(provider: Provider) -> None:
    if provider not in ALLOWED:
        raise ProviderBlocked(
            f"{provider} is blocked by the subscription-first policy. Use a subscription CLI or a local model."
        )


def child_env(source: Mapping[str, str] | None = None) -> dict[str, str]:
    source = os.environ if source is None else source
    return {k: source[k] for k in _ENV_ALLOWLIST if k in source}
