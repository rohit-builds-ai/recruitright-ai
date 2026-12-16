"""Run lifecycle: create a run row, then execute the graph in the background."""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.graph import execute_run
from app.config import Settings
from app.db import SessionLocal
from app.models import Candidate, Run
from app.providers import get_provider

log = logging.getLogger("recruitright.runs")


class RunConflict(ValueError):
    pass


def create_run(db: Session, settings: Settings, cand: Candidate) -> Run:
    active = db.scalar(select(Run).where(Run.candidate_id == cand.id, Run.status.in_(("queued", "running"))))
    if active is not None:
        raise RunConflict(f"A run is already in progress for this candidate ({active.id}).")
    provider_name = get_provider(settings).name
    run = Run(
        candidate_id=cand.id,
        role_id=cand.role_id,
        status="queued",
        provider=provider_name,
        max_steps=settings.agent_max_steps + max(0, len(cand.role.criteria) - 1),
    )
    db.add(run)
    db.commit()
    return run


def run_in_background(run_id: str, settings: Settings, actor: str, as_of: date | None = None) -> None:
    """Entry point for BackgroundTasks: uses its own DB session."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return
        execute_run(
            db,
            run,
            get_provider(settings),
            timeout_s=settings.tool_timeout_seconds,
            max_retries=settings.tool_max_retries,
            as_of=as_of,
            actor=actor,
        )
    except Exception:  # noqa: BLE001 - never crash the worker; mark the run failed
        log.exception("background_run_failed", extra={"run_id": run_id})
        db.rollback()
        run = db.get(Run, run_id)
        if run is not None and run.status in ("queued", "running"):
            run.status, run.error = "failed", "Internal error while executing the run."
            db.commit()
    finally:
        db.close()
