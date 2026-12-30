"""Finds the files that only one project uses. Scenes, stills and sources are shared by content."""

import json
import shutil
import uuid
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .activities import still_path
from .config import settings
from .db import SceneRender, Source, StoryboardRow
from .schemas import Scene


def _samples() -> tuple[set[str], set[str]]:
    """Scene keys and source hashes of the sample videos. Demo projects can be added again from them."""
    keys, digests = set(), set()
    for report in (settings.data_dir / "exports").glob("*-sample/qa-report.json"):
        keys |= set(json.loads(report.read_text())["scene_keys"])
        digests.add(json.loads(report.with_name("storyboard.json").read_text())["source_sha256"])
    return keys, digests


def _stills(boards: list[dict]) -> set[Path]:
    found = set()
    for scene in {json.dumps(s, sort_keys=True) for b in boards for s in b["scenes"]}:
        try:
            found.add(still_path(Scene.model_validate_json(scene)))
        except ValidationError:
            continue  # An older format has no picture under a current key.
    return found


async def own_files(db: AsyncSession, project_id: uuid.UUID) -> list[Path]:
    keys, digests = _samples()
    mine: dict[str, set] = {"scenes": set(), "sources": set()}
    others: dict[str, set] = {"scenes": keys, "sources": digests}
    for pid, result in await db.execute(select(SceneRender.project_id, SceneRender.result)):
        if result:
            (mine if pid == project_id else others)["scenes"].add(result["key"])
    for pid, digest in await db.execute(select(Source.project_id, Source.sha256)):
        (mine if pid == project_id else others)["sources"].add(digest)
    boards: dict[bool, list[dict]] = {True: [], False: []}
    for pid, content in await db.execute(select(StoryboardRow.project_id, StoryboardRow.content)):
        boards[pid == project_id].append(content)
    data = settings.data_dir
    # Built from the id. The folder stored with an export can point at the shared samples.
    return [
        data / "exports" / str(project_id),
        data / "plans" / str(project_id),
        *(data / "scenes" / key for key in mine["scenes"] - others["scenes"]),
        *(data / "sources" / f"{digest}.md" for digest in mine["sources"] - others["sources"]),
        *(_stills(boards[True]) - _stills(boards[False])),
    ]


def remove(paths: list[Path]) -> None:
    for path in paths:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)
