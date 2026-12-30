"""Demo projects made from the real sample videos in data/exports. Nothing is invented.

uv run python -m rendermind.demo            add them (safe to run again)
uv run python -m rendermind.demo --remove   take them out again; the files stay
"""

import argparse
import asyncio
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete

from . import sources
from .config import settings
from .db import Claim, Event, Export, Project, SceneRender, Session, Source, StoryboardRow
from .produce import sha256
from .schemas import Storyboard

SAMPLES = {
    "host-sample": ("Reinforcement Learning, with a class host", "Beginners"),
    "phase0-sample": ("Neural network basics", "Beginners"),
}


def _id(name: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"rendermind-demo/{name}")


def read(name: str) -> dict[str, Any] | None:
    """None unless the video, its report, its storyboard and its source all exist and agree."""
    folder = settings.data_dir / "exports" / name
    try:
        report = json.loads((folder / "qa-report.json").read_text())
        content = json.loads((folder / "storyboard.json").read_text())
        results = [
            json.loads((settings.data_dir / "scenes" / key / "result.json").read_text())
            for key in report["scene_keys"]
        ]
        source = settings.data_dir / "sources" / f"{content['source_sha256']}.md"
        digest, cards = sources.parse_cards(source)
    except (OSError, KeyError, ValueError):
        return None
    board = Storyboard.model_validate(content)
    video = folder / "video.mp4"
    if not video.exists() or digest != board.source_sha256 or sha256(video) != report["video_sha256"]:
        return None
    return {
        "folder": folder,
        "report": report,
        "board": board,
        "results": results,
        "source": source,
        "cards": cards,
        "made_at": datetime.fromtimestamp(video.stat().st_mtime, UTC),
    }


async def add(name: str, sample: dict[str, Any]) -> bool:
    title, audience = SAMPLES[name]
    pid, board, made_at = _id(name), sample["board"], sample["made_at"]
    seconds = sum(r["seconds"] for r in sample["results"])
    async with Session.begin() as db:
        if await db.get(Project, pid):
            return False
        db.add(
            Project(
                id=pid,
                title=title,
                audience=audience,
                stage="awaiting_final_approval",
                demo=True,
                created_at=made_at,
            )
        )
        await db.flush()
        source = Source(
            project_id=pid,
            revision=1,
            filename=f"{name}.md",
            sha256=board.source_sha256,
            path=str(sample["source"]),
            rights="owned",
            created_at=made_at,
        )
        db.add(source)
        await db.flush()
        db.add_all(
            Claim(
                source_id=source.id,
                number=c.number,
                term=c.term,
                text=c.definition,
                line=c.evidence.line,
                origin=c.evidence.origin,
            )
            for c in sample["cards"]
        )
        db.add(
            StoryboardRow(
                project_id=pid,
                revision=1,
                digest=board.digest(),
                content=board.model_dump(mode="json"),
                findings={"items": []},
                created_at=made_at,
            )
        )
        db.add_all(
            SceneRender(
                project_id=pid,
                storyboard_revision=1,
                scene_id=r["scene_id"],
                status="done",
                frames_done=r["frames"],
                frames_total=r["frames"],
                result=r,
                updated_at=made_at,
            )
            for r in sample["results"]
        )
        db.add(
            Export(
                project_id=pid,
                storyboard_revision=1,
                digest=sample["report"]["video_sha256"],
                directory=str(sample["folder"]),
                report=sample["report"],
                created_at=made_at,
            )
        )
        db.add(
            Event(
                project_id=pid,
                kind="demo",
                message=f"Sample video added: {len(board.scenes)} scenes, {seconds:.1f} seconds",
                created_at=made_at,
            )
        )
    return True


async def remove() -> int:
    async with Session.begin() as db:
        gone = await db.execute(delete(Project).where(Project.demo).returning(Project.id))
        return len(gone.all())


async def main(take_out: bool) -> None:
    if take_out:
        print(f"Removed {await remove()} demo projects. The files are still in {settings.data_dir}")
        return
    for name in SAMPLES:
        sample = await asyncio.to_thread(read, name)
        if sample is None:
            print(f"{name}: skipped, because its files are missing or do not match")
        else:
            print(f"{name}: {'added' if await add(name, sample) else 'already there'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--remove", action="store_true")
    asyncio.run(main(parser.parse_args().remove))
