# Architecture

```
Studio (Next.js :53100) → API (FastAPI :58080) → Temporal (:57233) → worker on the host
                                 ↓                                       ├ claude / codex CLI
                          PostgreSQL (:55432)                            ├ Kokoro voice (local)
                                                                         └ Blender (sandboxed), FFmpeg
```

| Module (`backend/rendermind/`) | Job |
| --- | --- |
| `policy.py` | Which providers may run, and the environment that child processes get |
| `agents.py` | Claude Code and Codex adapters |
| `schemas.py` | Every artifact that agents and workers exchange |
| `sources.py` | Reads a lesson file into cards with evidence |
| `planner.py` | Storyboard agent, fact-check agent, repair loop, source-fidelity gate |
| `voice.py`, `captions.py` | Narration, caption timing, SRT and VTT |
| `render.py`, `blender/scene.py` | Sandboxed Blender run and the trusted scene template |
| `media.py`, `produce.py` | Encoding, assembly, technical checks, content-addressed scene cache |
| `workflow.py`, `activities.py`, `worker.py` | Durable execution |
| `store.py`, `db.py`, `api.py` | State, approvals, HTTP |

## Rules that hold the design together

- **Agents never write code.** They return data that must match a strict schema. Definitions are copied from the source. The teacher's explanation is written by Claude, checked by Codex and marked for human approval.
- **The host is code, not a downloaded model.** `blender/presenter.py` builds him. His mouth follows the phoneme times from the voice.
- **Approvals name a hash.** `store.production_allowed` compares the newest decision with the newest storyboard hash. An edit creates a new hash, so old approvals stop counting. The render activity checks this again.
- **Scenes are cached by content.** `produce.scene_key` covers the scene, template, voice, size and settings. A changed scene renders again. The others are reused.
- **Signals only wake the workflow.** The database decides what is approved.

## Agent roles

The PRD's roles are responsibilities, not separate processes.

| Responsibility | Where it lives |
| --- | --- |
| Producer | Temporal workflow |
| Knowledge, evidence | `sources.py` (deterministic) |
| Storyboard, art direction | Claude Code |
| Fact checking | Codex, a different provider from the planner |
| Remediation | Repair loop in `planner.plan_chapter` |
| Voice, captions, animation, composition | Local workers |
| Quality assurance | Codex for content; `render.check_layout`, `media.verify` and `media.inspect` for the file |
| Thumbnail, SEO, publishing | Not built |

## Data

Media lives in `data/` (ignored by Git): `sources/`, `stills/`, `scenes/<key>/`, `exports/<project>/r<revision>/`, `models/`. Change the schema in `db.py`, then run `uv run alembic revision --autogenerate -m "..."`.

Back up with `docker compose exec postgres pg_dump -U rendermind rendermind > backup.sql` and copy `data/`. No restore has been rehearsed yet.
