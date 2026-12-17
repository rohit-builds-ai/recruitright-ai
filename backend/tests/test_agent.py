"""Agent workflow tests: tool runner guards, graph routing, failure recovery, idempotency."""

from __future__ import annotations

import time
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agent import graph as graph_mod
from app.agent.graph import NODE_ORDER, execute_run
from app.agent.runner import StepLimitExceeded, ToolFailed, ToolRunner
from app.agent.tools import TOOL_SCHEMAS
from app.models import Candidate, EmailDraft, Run
from app.providers.base import ProviderError
from app.providers.demo import DemoProvider

from .conftest import make_pdf, resume_text, upload

AS_OF = date(2026, 12, 1)


def _setup(client: TestClient, role: dict, file: str = "backend_01_ava.txt") -> str:
    res = upload(client, role["id"], "cv.pdf", make_pdf(resume_text(file)))
    assert res["ok"], res
    return res["candidate_id"]


def _run(db: Session, cand_id: str, provider, max_steps: int = 30, retries: int = 2) -> Run:  # type: ignore[no-untyped-def]
    cand = db.get(Candidate, cand_id)
    assert cand is not None
    run = Run(candidate_id=cand.id, role_id=cand.role_id, provider=provider.name, max_steps=max_steps)
    db.add(run)
    db.commit()
    return execute_run(db, run, provider, timeout_s=2, max_retries=retries, as_of=AS_OF)


# ----------------------------------------------------------------- runner


class _FakeRun:
    def __init__(self, max_steps: int) -> None:
        self.id, self.steps, self.max_steps, self.events = "r", 0, max_steps, []


class _FakeDB:
    def __init__(self) -> None:
        self.rows: list = []

    def add(self, row) -> None:  # type: ignore[no-untyped-def]
        self.rows.append(row)

    def commit(self) -> None:
        pass


def _runner(max_steps: int = 10, retries: int = 2, timeout: float = 1.0) -> tuple[ToolRunner, _FakeDB]:
    db = _FakeDB()
    r = ToolRunner(db, _FakeRun(max_steps), timeout_s=timeout, max_retries=retries, sleep=lambda _s: None)  # type: ignore[arg-type]
    return r, db


def test_runner_retries_retryable_then_succeeds() -> None:
    runner, db = _runner()
    calls = {"n": 0}

    def flaky() -> int:
        calls["n"] += 1
        if calls["n"] < 3:
            raise ProviderError("temporary")
        return 42

    assert runner.call("n", "t", flaky, input_summary={}, summarize=lambda r: {"r": r}) == 42
    assert [e.status for e in db.rows] == ["retry", "retry", "ok"]


def test_runner_does_not_retry_non_retryable() -> None:
    runner, db = _runner()

    def bad() -> int:
        raise ProviderError("auth", retryable=False)

    with pytest.raises(ToolFailed):
        runner.call("n", "t", bad, input_summary={}, summarize=lambda r: {})
    assert [e.status for e in db.rows] == ["error"]


def test_runner_bounded_retries() -> None:
    runner, db = _runner(retries=2)

    def always() -> int:
        raise ProviderError("down")

    with pytest.raises(ToolFailed):
        runner.call("n", "t", always, input_summary={}, summarize=lambda r: {})
    assert len(db.rows) == 3  # 1 + 2 retries


def test_runner_timeout() -> None:
    runner, db = _runner(retries=0, timeout=0.2)

    def slow() -> int:
        time.sleep(1.0)
        return 1

    with pytest.raises(ToolFailed) as exc:
        runner.call("n", "t", slow, input_summary={}, summarize=lambda r: {})
    assert "Timed out" in exc.value.message


def test_runner_step_budget() -> None:
    runner, _ = _runner(max_steps=2)
    for _ in range(2):
        runner.call("n", "t", lambda: 1, input_summary={}, summarize=lambda r: {})
    with pytest.raises(StepLimitExceeded):
        runner.call("n", "t", lambda: 1, input_summary={}, summarize=lambda r: {})


def test_tool_schemas_reject_unknown_fields() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        TOOL_SCHEMAS["match_candidate"](role_id="a", candidate_id="b", hire=True)


# ----------------------------------------------------------------- graph


def test_graph_has_no_send_node() -> None:
    assert "send_email" not in NODE_ORDER
    assert all("send" not in n for n in NODE_ORDER)


def test_full_run_completes_and_creates_unapproved_draft(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role)
    run = _run(db, cand_id, DemoProvider())
    assert run.status == "completed", run.error
    assert run.summary and run.summary["completed_nodes"] == NODE_ORDER
    cand = db.get(Candidate, cand_id)
    assert cand and cand.profile and len(cand.evidence) == 5 and cand.questions
    drafts = db.query(EmailDraft).filter_by(candidate_id=cand_id).all()
    assert len(drafts) == 1 and drafts[0].status == "draft" and drafts[0].sent_at is None
    tools_called = [e.tool for e in run.events if e.tool]
    assert tools_called[0] == "parse_resume"  # criteria already extracted at role creation
    assert "send_email" not in tools_called


def test_rerun_is_idempotent(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role)
    _run(db, cand_id, DemoProvider())
    _run(db, cand_id, DemoProvider())
    db.expire_all()
    cand = db.get(Candidate, cand_id)
    assert cand is not None
    assert len(cand.evidence) == 5
    assert len([d for d in cand.drafts if d.status == "draft"]) == 1
    n_q = len(cand.questions)
    _run(db, cand_id, DemoProvider())
    db.expire_all()
    assert len(db.get(Candidate, cand_id).questions) == n_q  # type: ignore[union-attr]


class _FlakyAssess(DemoProvider):
    """Fails every assessment of the Kafka criterion; everything else works."""

    def assess_criterion(self, criterion, resume_text, as_of):  # type: ignore[no-untyped-def]
        if "Kafka" in criterion.keywords:
            raise ProviderError("simulated outage")
        return super().assess_criterion(criterion, resume_text, as_of)


def test_partial_failure_is_recorded_and_run_continues(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role)
    run = _run(db, cand_id, _FlakyAssess(), retries=1)
    assert run.status == "partial"
    assert "draft_email" in run.summary["completed_nodes"]  # type: ignore[index]
    assert any(e.status == "retry" for e in run.events)
    assert any(e.status == "skipped" for e in run.events)
    assert len(db.get(Candidate, cand_id).evidence) == 4  # type: ignore[union-attr]


class _BrokenParse(DemoProvider):
    def extract_profile(self, resume_text, as_of):  # type: ignore[no-untyped-def]
        raise ProviderError("bad credentials", retryable=False)


def test_fatal_failure_halts_and_routes_to_finalize(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role)
    run = _run(db, cand_id, _BrokenParse())
    assert run.status == "failed"
    assert "parse_resume failed" in (run.error or "")
    assert run.summary["completed_nodes"] == ["ensure_criteria"]  # type: ignore[index]
    assert not db.query(EmailDraft).filter_by(candidate_id=cand_id).all()


def test_step_budget_stops_run_safely(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role)
    run = _run(db, cand_id, DemoProvider(), max_steps=3)
    assert run.status in ("partial", "failed")
    assert "Step budget" in (run.error or "") or run.status == "partial"
    assert run.steps <= 3


class _Hallucinating(DemoProvider):
    """Returns 'supported' with a quote that is not in the resume."""

    def assess_criterion(self, criterion, resume_text, as_of):  # type: ignore[no-untyped-def]
        from app.domain import CriterionAssessment, QuoteClaim

        return CriterionAssessment(
            status="supported",
            confidence="high",
            explanation="Clearly an expert.",
            evidence=[QuoteClaim(quote="10 years leading Kubernetes at Google")],
        )


def test_ungrounded_claims_are_discarded(client: TestClient, role: dict, db: Session) -> None:
    cand_id = _setup(client, role, "backend_05_eli.txt")
    run = _run(db, cand_id, _Hallucinating())
    cand = db.get(Candidate, cand_id)
    assert cand is not None
    assert all(e.status == "not_found" and e.dropped_claims == 1 and e.evidence == [] for e in cand.evidence)
    assert any("unverifiable" in w for w in run.summary["warnings"])  # type: ignore[index]


def test_graph_crash_is_contained(client: TestClient, role: dict, db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    cand_id = _setup(client, role)

    def boom(ctx):  # type: ignore[no-untyped-def]
        raise RuntimeError("compile failure")

    monkeypatch.setattr(graph_mod, "build_graph", boom)
    run = _run(db, cand_id, DemoProvider())
    assert run.status == "failed" and "RuntimeError" in (run.error or "")


def test_rerun_refreshes_profile(client: TestClient, role: dict, db: Session) -> None:
    """A re-run re-parses the resume, so parser fixes (and stale or tampered profiles) are not carried forward."""
    cid = _setup(client, role)
    _run(db, cid, DemoProvider())
    cand = db.get(Candidate, cid)
    assert cand is not None and cand.profile is not None
    cand.profile = {**cand.profile, "skills": [{"name": "COBOL", "source": None}]}
    db.commit()
    _run(db, cid, DemoProvider())
    db.refresh(cand)
    names = {s["name"] for s in cand.profile["skills"]}
    assert "COBOL" not in names and "Python" in names
