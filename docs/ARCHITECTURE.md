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
| `standard.py` | The video standard: length, structure, word limits and how a lesson is cut into parts |
| `planner.py` | Storyboard, title and fact-check agents, repair loop, source-fidelity gate |
| `learning.py` | Counts repeated problems and picks advice for the next prompts |
| `publish.py` | Chapter times and the text for YouTube |
| `voice.py`, `captions.py` | Narration, caption timing, SRT and VTT |
| `render.py`, `blender/scene.py` | Sandboxed Blender run and the trusted scene template |
| `media.py`, `produce.py` | Encoding, assembly, technical checks, content-addressed scene cache |
| `workflow.py`, `activities.py`, `worker.py` | Durable execution |
| `store.py`, `db.py`, `api.py` | State, approvals, HTTP commands |
| `studio.py` | Read-only lists for the studio screens, plus the cover choice |
| `auth.py`, `admin.py` | Sign-in, sessions and the command that sets the administrator |
| `demo.py` | Adds or removes the demo projects |

## Rules that hold the design together

- **Agents never write code.** They return data that must match a strict schema. Definitions are copied from the source. The teacher's explanation is written by Claude, checked by Codex and marked for approval.
- **Pasted text becomes a normal lesson file.** `lesson.py` asks Claude for chapters, terms and an exact quote for each term. The server rejects quotes that are not in the text. Codex checks the definitions, Claude gets one chance to fix them, and terms that are still wrong are removed with a note.
- **Presenter selection.** Blender builds the illustrated host in `blender/presenter.py`. The Engr Mejba Ahmed profile has an indigo hoodie with the RenderMind emblem, dark glasses, a two-line badge and a website. Host motion uses speech timing, seeded gestures and blinks. The presenter script digest participates in scene caching. The original photo stays on the studio covers.
- **Series.** Projects and Videos group split uploads by base title and batch creation time. The API stamps each successive part one millisecond earlier. Standalone uploads stay separate.
- **Approvals name a hash.** `store.production_allowed` compares the newest decision with the newest storyboard hash. An edit creates a new hash, so old approvals stop counting. The render activity checks this again.
- **Scenes are cached by content.** `produce.scene_key` covers the scene, template, voice, size and settings. A changed scene renders again. The others are reused.
- **Signals only wake the workflow.** The database decides what is approved.

## Studio

`frontend/lib/pipeline.ts` turns stored project data into stages, roles and the next step. Every screen uses it, so they cannot disagree. A role is only shown as working when the stored data says so. `components/shell.tsx` asks who is signed in before it draws anything, then holds the navigation and system health. The dashboard opens with four figures and the latest activity. Below that it shows the current production as film (`screening.tsx`) and every waiting video as a track of scenes (`timeline.tsx`). Colours live in `app/globals.css`. A moving orange gradient always means running work. Yellow means a person must act, pink-red means a problem, cream means done and green means a system is ready.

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
| Opening, title, thumbnail words, YouTube text | Claude Code, checked by Codex (`planner.plan_package`) |
| Publishing | Not built |

## Data

Media lives in `data/` (ignored by Git): `sources/`, `stills/`, `scenes/<key>/`, `exports/<project>/r<revision>/`, `models/`. Change the schema in `db.py`, then run `uv run alembic revision --autogenerate -m "..."`.

Back up with `docker compose exec postgres pg_dump -U rendermind rendermind > backup.sql` and copy `data/`. No restore has been rehearsed yet.
