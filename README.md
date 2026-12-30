# RenderMind AI

Turns a lesson into a narrated, captioned, checked 4K video. It runs on your Mac and uses your Claude Code and Codex subscriptions. It makes no paid AI API calls.

**Status:** the core pipeline works from source file to verified 4K file. See [docs/STATUS.md](docs/STATUS.md) for what is done and what is not.

## Start

You need macOS, Blender in `/Applications`, FFmpeg, Docker (OrbStack), `uv`, Node.js, and signed-in `claude` and `codex` CLIs.

```bash
scripts/setup.sh                     # once: secrets, voice model, database
(cd frontend && npm ci)              # once
scripts/dev.sh                       # API, worker and studio
```

Open http://127.0.0.1:53100. To set your sign-in name and password, run one of these once and restart the studio:

```bash
cd backend
uv run python -m rendermind.admin                     # you type the password, only its hash is saved
uv run python -m rendermind.admin --generate <name>   # a strong password, written to LOGIN.txt (ignored by Git)
```

Until then, sign in with `RENDERMIND_API_TOKEN` from `.env`.

To fill the studio with two finished sample videos, if they are in `data/exports/`:

```bash
cd backend
uv run python -m rendermind.demo            # add
uv run python -m rendermind.demo --remove   # take out, the files stay
```

## Screens

| Screen | Use it to |
| --- | --- |
| Dashboard | See what runs, what waits for you and whether every system is ready |
| Projects, New production | Find a project or start one in four steps |
| Sources | Read every term with its line in your file |
| Harness | Watch each agent and worker, its runs, outputs and problems |
| Videos, Thumbnails | Watch and download videos, choose a cover |
| Approvals | Approve or send back, compare versions, read past decisions |
| Settings | See the provider policy, voice, render and storage values |

## How a video is made

1. **Ingest.** Paste any text, or upload a `.md` or `.txt` list of terms. Every definition keeps its line number and file hash. A long lesson becomes a series of videos of 1 to 5 minutes.
2. **Plan.** Claude Code writes the explanations, the pictures, the opening, the title and the thumbnail words. Codex checks them independently. Problems go back for up to two repairs.
3. **Your review.** You approve the screenplay and the storyboard. Nothing renders in 4K before that.
4. **Render.** Local voice, Blender scenes, captions timed from the voice model.
5. **Check.** FFprobe and FFmpeg measure the finished file.
6. **Final approval.** You approve the exact file by its hash, then download it.

To put a teacher on screen, add these lines to `.env` and restart:

```bash
RENDERMIND_HOST_NAME="Your Name"
RENDERMIND_HOST_ROLE="AI Engineer"
RENDERMIND_HOST_SPOKEN="Your Name"   # how the voice says it
RENDERMIND_VOICE=am_michael          # any Kokoro voice
RENDERMIND_AUTO_APPROVE=true         # continue without you when the checks find no blocking problem
```

Every video follows the [video standard](docs/VIDEO_STANDARD.md). More: [architecture](docs/ARCHITECTURE.md), [testing](docs/TESTING.md), [security](docs/SECURITY.md), [decisions](docs/adr/README.md).
