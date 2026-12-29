# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status

Phase 0 is complete and the core MVP pipeline works. `docs/STATUS.md` lists every requirement and its real state; keep it honest when you change something.

```bash
scripts/setup.sh                                                  # first run
scripts/dev.sh                                                    # API, worker, studio
cd backend && uv run pytest -q                                    # all tests (needs docker compose up)
cd backend && uv run pytest -q tests/test_api.py::test_upload_rules
cd backend && uv run ruff check rendermind tests
cd frontend && npm run typecheck && npm run lint && npm run build
```

`docs/ARCHITECTURE.md` explains the modules. `docs/adr/README.md` records decisions. `main.py` is an unused PyCharm sample.

## Source of truth

`RenderMind_AI_PRD_v1.0.docx` holds the full requirements (FR-01 to FR-20, NFR-01 to NFR-07), quality gates and roadmap. To read it as text on macOS:

```bash
textutil -convert txt -output <scratch-path>/prd.txt RenderMind_AI_PRD_v1.0.docx
```

The PRD is a proposed draft, not an approved spec. These points are still open, so ask instead of assuming: lesson duration, supported input formats, pilot hardware, renderer (Cycles or Eevee), default voice and TTS license, retention, and hosting.

## Target architecture (Redis, pgvector search and Three.js are not built)

```
Next.js UI → FastAPI control plane → Temporal workflows
  → agent CLI adapters / media workers → Blender + FFmpeg
  → QA + human review → export (P1: approved YouTube adapter)
```

Lifecycle: ingest → plan (script review) → design (storyboard review) → produce → assemble → QA → human approval → export.

Ownership boundaries:

- **Temporal** owns execution state. Activities need heartbeats, bounded retries, cancellation and idempotent effects. A worker restart must not lose committed scene artifacts.
- **PostgreSQL + pgvector** holds authoritative metadata. **Redis** is only for cache and progress fan-out.
- **Local filesystem** holds versioned media and scene artifacts.
- **Blender** is the final render authority. **Three.js** is preview only.
- **Services** run in Docker via OrbStack. Blender and CLI workers run on the host where required.
- **UI traffic** uses REST for commands and queries, and SSE or WebSocket for progress.

Scenes are the unit of work. Each has a versioned manifest, and an edit re-renders only the affected scenes and their downstream artifacts.

## Hard constraints

- **No direct paid OpenAI or Anthropic inference API calls.** Do not configure API keys for them or fall back to them silently. Agent intelligence comes from harness-managed adapters over the Claude Code and Codex CLIs, using supported subscription authentication. If entitlement, non-interactive use or quota is unavailable, pause with an actionable error. Never work around provider limits.
- **Optional providers are off by default.** Hugging Face API access needs separate enablement with cost limits. The ElevenLabs adapter stays disabled until explicitly enabled.
- **Agents exchange typed artifacts**, not free-form instructions. They never bypass review gates or invoke publishing directly.
- **Approvals bind to an exact artifact hash.** Any material change revokes them. Publishing needs its own explicit approval.
- **Factual claims need evidence.** Each substantive claim links to a source passage or is flagged for review.
- **Generated Blender scripts are untrusted.** Validate them, then run them in constrained workers with isolated job directories.
- **Blender is installed manually, not with Homebrew.** Use a configured executable path.
- **Report state honestly.** Never show failed or unverified work as complete. Label unknown provider usage as unknown. Verify final MP4s with `ffprobe`.

## Scope order

- **Phase 0 (feasibility) comes first:** prove CLI invocation, Blender host integration, local TTS, storage and one end-to-end scene.
- **P0 (MVP):** ingestion, script and storyboard review, agent harness, template-driven scenes, English narration, captions, QA, 3840×2160 export, manual publishing.
- **P1:** Three.js studio, asset library, 9:16 Shorts, thumbnails, YouTube OAuth.
- **P2:** multi-tenant SaaS and billing.
