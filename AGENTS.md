# Repository Guidelines

`CLAUDE.md` holds the shared rules for every coding agent: commands, architecture, ownership and hard constraints. Read it first. This file adds only what a contributor needs on top.

## Layout

- `backend/rendermind/` is the Python package. Tests are in `backend/tests/`.
- `frontend/` is the Next.js studio. Read `frontend/AGENTS.md` before changing it.
- `scripts/` sets up and runs everything. `docs/` holds status, architecture, security and decisions.
- `data/` and `.env` stay out of Git.

## Style

Python 3.12, typed, formatted by `ruff format`. TypeScript is strict. Comment only what the code cannot say.

## Tests

Use `pytest`. Name tests after the behaviour they prove. Replace agents and media in tests, but keep the database, Temporal and Blender real.

## Commits

Use Conventional Commits. Check the diff for secrets. Do not push unless the owner says so. List the commands you ran, and add screenshots for interface changes.
