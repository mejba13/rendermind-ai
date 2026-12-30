# Testing

Start the services first (`docker compose up -d --wait`). Tests use the separate `rendermind_test` database and a temporary data folder.

```bash
cd backend
uv run pytest -q                                        # everything
uv run pytest -q tests/test_api.py::test_upload_rules   # one test
uv run ruff check rendermind tests

cd ../frontend
npm run typecheck && npm run lint && npm run build
```

| File | Proves |
| --- | --- |
| `test_policy.py` | Paid providers are blocked, API keys never reach a child process, the sandbox works |
| `test_core.py` | Parsing, schemas, repair loop, source fidelity, captions, cache keys |
| `test_lesson.py` | Sorting pasted text: invented quotes, wrong terms, empty results, sign-in |
| `test_api.py` | Sign-in, uploads, approval gates, stale approvals, automatic approval, render order |
| `test_studio.py` | Studio lists, counts, version comparison, cover choice, limits on demo projects, no secrets in settings |
| `test_workflow.py` | Real Temporal: gates, worker restart, agent outage, cancel |
| `test_render.py` | Real Blender: smoke test, layout check, stop |

There are no automated browser tests in the repository. On 2026-12-30 a temporary script checked the studio in Chrome at 1440, 768 and 390 px. It also signed in, created a project, chose a cover and made decisions against a separate database.
