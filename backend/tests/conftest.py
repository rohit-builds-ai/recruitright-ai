"""Test configuration: isolated SQLite DB and upload dir, demo provider, no network."""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="recruitright-test-"))
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
        "UPLOAD_DIR": str(_TMP / "uploads"),
        "LLM_PROVIDER": "mock",
        "AUTO_MIGRATE": "true",
        "ANTHROPIC_API_KEY": "",
        "API_TOKEN": "",
    }
)
os.environ.pop("ANTHROPIC_API_KEY")
os.environ.pop("API_TOKEN")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402

RESUMES = Path(__file__).resolve().parent.parent / "demo_data" / "resumes"

BACKEND_JD = """Senior Backend Engineer
Requirements
- 4+ years of professional experience with Python
- Experience with PostgreSQL or MySQL
- Docker and Kubernetes in production
- Bachelor's degree in Computer Science or equivalent experience
Nice to have
- Experience with Kafka
"""


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:  # runs lifespan -> alembic upgrade head
        yield c
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture(autouse=True)
def _clean(client: TestClient) -> Iterator[None]:
    yield
    limiter.reset()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def db() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def resume_text(name: str) -> str:
    return (RESUMES / name).read_text(encoding="utf-8")


def make_pdf(text: str) -> bytes:
    from app.demo_seed import render_pdf

    return render_pdf(text)


def make_docx(text: str) -> bytes:
    from app.demo_seed import render_docx

    return render_docx(text)


@pytest.fixture
def role(client: TestClient) -> dict:
    r = client.post("/api/roles", json={"title": "Senior Backend Engineer", "description": BACKEND_JD})
    assert r.status_code == 201, r.text
    return r.json()


def upload(client: TestClient, role_id: str, name: str, data: bytes, mime: str = "application/pdf") -> dict:
    r = client.post(f"/api/roles/{role_id}/candidates", files=[("files", (name, data, mime))])
    assert r.status_code == 201, r.text
    return r.json()["results"][0]
