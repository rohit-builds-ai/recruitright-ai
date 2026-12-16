from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import EmailDraft
from app.schemas import ApproveIn, DraftOut, DraftPatch
from app.security import require_auth
from app.services import approvals
from app.services.approvals import ApprovalError

router = APIRouter(prefix="/api/drafts", tags=["approvals"])


def _draft(db: Session, draft_id: str) -> EmailDraft:
    d = db.get(EmailDraft, draft_id)
    if d is None:
        raise HTTPException(404, "Draft not found")
    return d


def _guard(fn):  # type: ignore[no-untyped-def]
    try:
        return fn()
    except ApprovalError as exc:
        raise HTTPException(409, detail={"code": exc.code, "message": exc.message}) from exc


@router.get("", response_model=list[DraftOut])
def list_drafts(
    status: Literal["draft", "approved", "sent", "discarded"] | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_auth),
) -> list[DraftOut]:
    q = select(EmailDraft).order_by(EmailDraft.updated_at.desc()).limit(200)
    if status:
        q = q.where(EmailDraft.status == status)
    return [DraftOut.model_validate(d) for d in db.scalars(q).all()]


@router.get("/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: str, db: Session = Depends(get_db), _: str = Depends(require_auth)) -> DraftOut:
    return DraftOut.model_validate(_draft(db, draft_id))


@router.patch("/{draft_id}", response_model=DraftOut)
def edit_draft(
    draft_id: str, body: DraftPatch, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> DraftOut:
    d = _draft(db, draft_id)
    return DraftOut.model_validate(
        _guard(lambda: approvals.update_draft(db, d, subject=body.subject, body=body.body, actor=actor))
    )


@router.post("/{draft_id}/approve", response_model=DraftOut)
def approve_draft(
    draft_id: str, body: ApproveIn, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> DraftOut:
    d = _draft(db, draft_id)
    return DraftOut.model_validate(
        _guard(lambda: approvals.approve(db, d, expected_hash=body.expected_hash, actor=actor))
    )


@router.post("/{draft_id}/revoke", response_model=DraftOut)
def revoke_draft(draft_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> DraftOut:
    d = _draft(db, draft_id)
    return DraftOut.model_validate(_guard(lambda: approvals.revoke(db, d, actor=actor)))


@router.post("/{draft_id}/discard", response_model=DraftOut)
def discard_draft(draft_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> DraftOut:
    d = _draft(db, draft_id)
    return DraftOut.model_validate(_guard(lambda: approvals.discard(db, d, actor=actor)))


@router.post("/{draft_id}/send", response_model=DraftOut)
def send_draft(draft_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> DraftOut:
    """Mock send. Requires an approval bound to the current content; repeat calls are no-ops."""
    d = _draft(db, draft_id)
    return DraftOut.model_validate(_guard(lambda: approvals.send_email(db, d, actor=actor)))
