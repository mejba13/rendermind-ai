import asyncio
import os
import tempfile
from pathlib import Path

# Set before any import: tests use their own database and data folder, never the real ones.
REAL_DATA = Path(__file__).resolve().parents[2] / "data"
os.environ["RENDERMIND_DB_NAME"] = "rendermind_test"
os.environ["RENDERMIND_DATA_DIR"] = tempfile.mkdtemp(prefix="rendermind-test-")
os.environ["RENDERMIND_API_TOKEN"] = "t" * 40
os.environ["RENDERMIND_HOST_NAME"] = ""
os.environ["RENDERMIND_AUTO_APPROVE"] = "false"
os.environ["RENDERMIND_ADMIN_USER"] = ""
os.environ["RENDERMIND_ADMIN_PASSWORD_HASH"] = ""

import asyncpg
import pytest

from rendermind.config import settings
from rendermind.db import Base, engine
from rendermind.schemas import Card, Evidence, Network

SOURCE = """# Mini
## Chapter 1: Basics
1. **Machine Learning (ML)** — Systems that learn patterns from data.
2. **Input Layer** — The first layer of a neural network.
## Chapter 2: More
3. **RAG** — Retrieve documents first, then answer.
"""

# Long enough that three terms make a video of the standard length.
EXPLANATION = " ".join(["A spam filter reads each new message and compares it with old ones."] * 7)


def _connect(database: str):
    return asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        user="rendermind",
        password=settings.db_password.get_secret_value(),
        database=database,
    )


@pytest.fixture(scope="session")
def database():
    async def prepare():
        admin = await _connect("rendermind")
        if not await admin.fetchval("select 1 from pg_database where datname = 'rendermind_test'"):
            await admin.execute("create database rendermind_test")
        await admin.close()
        assert engine.url.database == "rendermind_test"
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(prepare())


@pytest.fixture
def cards():
    evidence = Evidence(source_sha256="a" * 64, line=1, quote="q", origin="source")
    return [
        Card(
            number=n,
            term=f"Term {n}",
            definition=f"Meaning {n}.",
            chapter=1,
            chapter_title="One",
            evidence=evidence,
        )
        for n in (1, 2)
    ]


@pytest.fixture
def visual():
    return Network(layers=[2, 3, 1])
