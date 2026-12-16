"""Human approval gate and the (mock) email sender.

Invariants enforced here, in code, not by any model:
- A draft can only be sent when status == "approved" AND approved_hash == current content hash.
- Editing an approved draft revokes the approval.
- Sending is idempotent: a second send of a sent draft is a no-op returning the same receipt.
- The email provider is a mock; nothing leaves the process in this MVP.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import EmailDraft, new_id
from app.services import audit
from app.services.drafts import content_hash


class ApprovalError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def update_draft(db: Session, draft: EmailDraft, *, subject: str, body: str, actor: str) -> EmailDraft:
    if draft.status in ("sent", "discarded"):
        raise ApprovalError("draft_locked", f"A {draft.status} draft cannot be edited.")
    new_hash = content_hash(draft.to_address, subject, body)
    revoked = draft.status == "approved" and new_hash != draft.approved_hash
    draft.subject, draft.body, draft.content_hash = subject, body, new_hash
    if revoked:
        draft.status, draft.approved_hash, draft.approved_by, draft.approved_at = "draft", None, None, None
    audit.record(db, actor, "draft.edited", "email_draft", draft.id, approval_revoked=revoked)
    db.commit()
    return draft


def approve(db: Session, draft: EmailDraft, *, expected_hash: str, actor: str) -> EmailDraft:
    """Approve the exact content the reviewer saw (expected_hash must match)."""
    if draft.status == "sent":
        raise ApprovalError("already_sent", "This draft has already been sent.")
    if draft.status == "discarded":
        raise ApprovalError("discarded", "This draft was discarded.")
    if not draft.to_address:
        raise ApprovalError("no_recipient", "The draft has no recipient address; add one before approving.")
    if expected_hash != draft.content_hash:
        raise ApprovalError("stale_content", "The draft changed since you reviewed it. Review it again.")
    draft.status = "approved"
    draft.approved_hash = draft.content_hash
    draft.approved_by = actor
    draft.approved_at = datetime.now(UTC)
    audit.record(db, actor, "draft.approved", "email_draft", draft.id, content_hash=draft.content_hash[:12])
    db.commit()
    return draft


def revoke(db: Session, draft: EmailDraft, *, actor: str) -> EmailDraft:
    if draft.status != "approved":
        raise ApprovalError("not_approved", "Only an approved draft can be un-approved.")
    draft.status, draft.approved_hash, draft.approved_by, draft.approved_at = "draft", None, None, None
    audit.record(db, actor, "draft.approval_revoked", "email_draft", draft.id)
    db.commit()
    return draft


def discard(db: Session, draft: EmailDraft, *, actor: str) -> EmailDraft:
    if draft.status == "sent":
        raise ApprovalError("already_sent", "A sent draft cannot be discarded.")
    draft.status = "discarded"
    audit.record(db, actor, "draft.discarded", "email_draft", draft.id)
    db.commit()
    return draft


def send_email(db: Session, draft: EmailDraft, *, actor: str) -> EmailDraft:
    """The only code path that 'sends'. Mock transport: records a receipt, sends nothing."""
    if draft.status == "sent":
        return draft  # idempotent: never send twice
    if draft.status != "approved" or not draft.approved_hash:
        raise ApprovalError("approval_required", "Sending requires an explicit recruiter approval.")
    if draft.approved_hash != content_hash(draft.to_address, draft.subject, draft.body):
        raise ApprovalError("approval_mismatch", "Draft content differs from what was approved.")
    draft.status = "sent"
    draft.sent_at = datetime.now(UTC)
    draft.send_receipt = f"mock-{new_id()[:12]}"
    draft.provider = "mock"
    audit.record(db, actor, "email.sent_mock", "email_draft", draft.id, receipt=draft.send_receipt)
    db.commit()
    return draft
