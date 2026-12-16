"""Candidate intake (upload -> validate -> store -> extract text) and coverage summaries."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Candidate, ResumeDocument, Role
from app.schemas import Coverage, UploadResult
from app.services import audit
from app.services.documents import DocumentError, delete_stored, extract, safe_filename, store_file


def ingest_resume(
    db: Session, settings: Settings, role: Role, filename: str, data: bytes, *, actor: str, synthetic: bool = False
) -> UploadResult:
    name = safe_filename(filename)
    try:
        doc = extract(
            name,
            data,
            max_bytes=int(settings.max_resume_mb * 1024 * 1024),
            max_pages=settings.max_resume_pages,
            min_chars=settings.min_resume_chars,
        )
    except DocumentError as exc:
        audit.record(db, actor, "resume.rejected", "role", role.id, reason=exc.code)
        db.commit()
        return UploadResult(filename=name, ok=False, error_code=exc.code, message=exc.message)

    dup = db.scalar(
        select(ResumeDocument).join(Candidate).where(Candidate.role_id == role.id, ResumeDocument.sha256 == doc.sha256)
    )
    if dup is not None:
        return UploadResult(
            filename=name,
            ok=False,
            error_code="duplicate",
            candidate_id=dup.candidate_id,
            message="This exact file was already uploaded for this role.",
        )

    stored = store_file(settings.upload_dir, data, doc.file_type)
    cand = Candidate(role_id=role.id, is_synthetic=synthetic)
    db.add(cand)
    db.flush()
    db.add(
        ResumeDocument(
            candidate_id=cand.id,
            original_filename=name,
            stored_name=stored,
            file_type=doc.file_type,
            size_bytes=len(data),
            sha256=doc.sha256,
            page_count=doc.page_count,
            text=doc.text,
            parse_status="parsed",
            parse_error="; ".join(doc.warnings)[:500] or None,
        )
    )
    audit.record(
        db,
        actor,
        "resume.uploaded",
        "candidate",
        cand.id,
        role_id=role.id,
        file_type=doc.file_type,
        size_bytes=len(data),
    )
    db.commit()
    return UploadResult(filename=name, ok=True, candidate_id=cand.id, warnings=doc.warnings)


def delete_candidate(db: Session, settings: Settings, cand: Candidate, *, actor: str) -> None:
    if cand.document:
        delete_stored(settings.upload_dir, cand.document.stored_name)
    audit.record(db, actor, "candidate.deleted", "candidate", cand.id, role_id=cand.role_id)
    db.delete(cand)
    db.commit()


def purge_expired(db: Session, settings: Settings, *, actor: str) -> int:
    cutoff = datetime.now(UTC) - timedelta(days=settings.retention_days)
    old = db.scalars(select(Candidate).where(Candidate.created_at < cutoff)).all()
    for cand in old:
        if cand.document:
            delete_stored(settings.upload_dir, cand.document.stored_name)
        db.delete(cand)
    audit.record(
        db, actor, "retention.purged", "system", None, deleted=len(old), retention_days=settings.retention_days
    )
    db.commit()
    return len(old)


def coverage(role: Role, cand: Candidate) -> Coverage:
    by = {e.criterion_id: e.status for e in cand.evidence}
    must = [c for c in role.criteria if c.kind == "must"]
    nice = [c for c in role.criteria if c.kind == "nice"]
    return Coverage(
        must_total=len(must),
        must_supported=sum(1 for c in must if by.get(c.id) == "supported"),
        must_partial=sum(1 for c in must if by.get(c.id) == "partial"),
        must_missing=sum(1 for c in must if by.get(c.id) in ("not_found", "contradicted")),
        nice_total=len(nice),
        nice_supported=sum(1 for c in nice if by.get(c.id) == "supported"),
        assessed=bool(by),
    )
