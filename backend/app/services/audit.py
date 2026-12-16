"""Append-only audit log helper. Callers must not pass resume text or contact details."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent

_FORBIDDEN_KEYS = {"text", "body", "email", "to_address", "resume", "quote", "phone"}


def record(db: Session, actor: str, action: str, entity_type: str, entity_id: str | None, **detail: Any) -> None:
    safe = {k: v for k, v in detail.items() if k not in _FORBIDDEN_KEYS}
    db.add(AuditEvent(actor=actor, action=action, entity_type=entity_type, entity_id=entity_id, detail=safe))
