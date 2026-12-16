from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import __version__
from app.config import Settings, get_settings
from app.db import get_db
from app.models import AuditEvent, Candidate, EmailDraft, Role, Run
from app.prompts.tasks import PROMPT_VERSION
from app.providers import provider_status
from app.schemas import AuditOut, DashboardOut, RunOut
from app.security import require_auth
from app.services.candidates import purge_expired

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ready"}


@router.get("/version")
def version() -> dict[str, str]:
    return {"version": __version__, "prompt_version": PROMPT_VERSION}


@router.get("/system/status")
def status(settings: Settings = Depends(get_settings), _: str = Depends(require_auth)) -> dict[str, object]:
    return {
        "app_env": settings.app_env,
        "provider": provider_status(settings),
        "email_provider": "mock (no external sending)",
        "database": "postgresql" if settings.database_url.startswith("postgres") else "sqlite",
        "auth_required": settings.auth_required,
        "limits": {
            "max_resume_mb": settings.max_resume_mb,
            "max_resume_pages": settings.max_resume_pages,
            "agent_max_steps": settings.agent_max_steps,
            "tool_timeout_seconds": settings.tool_timeout_seconds,
            "tool_max_retries": settings.tool_max_retries,
        },
        "retention_days": settings.retention_days,
        "prompt_version": PROMPT_VERSION,
        "version": __version__,
    }


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings), _: str = Depends(require_auth)
) -> DashboardOut:
    week = datetime.now(UTC) - timedelta(days=7)
    stage_rows = db.execute(select(Candidate.stage, func.count()).group_by(Candidate.stage)).all()
    stage_counts = {s: 0 for s in ("new", "reviewing", "interview", "closed")}
    stage_counts.update({s: n for s, n in stage_rows})
    recent_runs = db.scalars(select(Run).order_by(Run.started_at.desc()).limit(8)).all()
    activity = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(10)).all()
    return DashboardOut(
        open_roles=db.scalar(select(func.count()).select_from(Role).where(Role.status == "open")) or 0,
        candidates=db.scalar(select(func.count()).select_from(Candidate)) or 0,
        awaiting_review=stage_counts.get("new", 0) + stage_counts.get("reviewing", 0),
        pending_approvals=db.scalar(
            select(func.count()).select_from(EmailDraft).where(EmailDraft.status.in_(("draft", "approved")))
        )
        or 0,
        runs_last_7_days=db.scalar(select(func.count()).select_from(Run).where(Run.started_at >= week)) or 0,
        failed_runs_last_7_days=db.scalar(
            select(func.count()).select_from(Run).where(Run.started_at >= week, Run.status == "failed")
        )
        or 0,
        stage_counts=stage_counts,
        recent_runs=[RunOut.model_validate(r) for r in recent_runs],
        recent_activity=[AuditOut.model_validate(a) for a in activity],
        provider=provider_status(settings),
    )


@router.get("/activity", response_model=list[AuditOut])
def activity(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_auth),
) -> list[AuditOut]:
    q = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit)
    if action:
        q = q.where(AuditEvent.action.startswith(action))
    return [AuditOut.model_validate(a) for a in db.scalars(q).all()]


@router.post("/maintenance/purge-expired")
def purge(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings), actor: str = Depends(require_auth)
) -> dict[str, int]:
    return {"deleted_candidates": purge_expired(db, settings, actor=actor)}


@router.post("/demo/seed")
def seed(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings), actor: str = Depends(require_auth)
) -> dict[str, object]:
    """Load clearly-labelled synthetic demo data. Disabled in production."""
    if settings.app_env == "production":
        raise HTTPException(403, "Demo data cannot be loaded in production.")
    from app.demo_seed import seed_demo

    return seed_demo(db, settings, actor=actor)
