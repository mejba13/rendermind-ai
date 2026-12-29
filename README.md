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

Open http://127.0.0.1:53100 and sign in with `RENDERMIND_API_TOKEN` from `.env`.

## How a video is made

1. **Ingest.** Upload a `.md` or `.txt` list of terms. Every definition keeps its line number and file hash.
2. **Plan.** Claude Code picks a picture for each term. Codex checks it independently. Problems go back for up to two repairs.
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
```

More: [architecture](docs/ARCHITECTURE.md), [testing](docs/TESTING.md), [security](docs/SECURITY.md), [decisions](docs/adr/README.md).
