"""Typed agent tools.

Each tool validates its input with a Pydantic model, performs model/provider
work through the ToolRunner (timeout + retries + trace), and persists results
idempotently on the calling thread's DB session. None of these tools has an
external side effect: `send_email` lives in app.services.approvals and is only
reachable through the explicit human-approval API, never from the graph.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.runner import ToolFailed, ToolRunner
from app.domain import CandidateProfile, CriterionDraft
from app.models import Candidate, Criterion, EmailDraft, EvidenceResult, InterviewQuestion, Role
from app.providers.base import AssessedCriterion, Provider, ProviderError
from app.services.documents import split_sections
from app.services.drafts import content_hash
from app.services.grounding import verify_quotes
from app.services.injection import find_injection_lines


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RoleInput(_In):
    role_id: str


class CandidateInput(_In):
    candidate_id: str


class RoleCandidateInput(_In):
    role_id: str
    candidate_id: str


class DraftInput(_In):
    candidate_id: str
    context: str = "interview_invitation"


TOOL_SCHEMAS: dict[str, type[BaseModel]] = {
    "extract_role_criteria": RoleInput,
    "parse_resume": CandidateInput,
    "get_candidate_profile": CandidateInput,
    "match_candidate": RoleCandidateInput,
    "generate_interview_questions": RoleCandidateInput,
    "draft_followup_email": DraftInput,
}


def criterion_draft(c: Criterion) -> CriterionDraft:
    return CriterionDraft(
        text=c.text,
        kind=c.kind,  # type: ignore[arg-type]
        category=c.category,  # type: ignore[arg-type]
        keywords=list(c.keywords or []),
        match_mode=c.match_mode,  # type: ignore[arg-type]
        min_years=c.min_years,
        ambiguity_note=c.ambiguity_note,
    )


# --------------------------------------------------------------------------- tools


def extract_role_criteria(db: Session, runner: ToolRunner | None, provider: Provider, inp: RoleInput) -> int:
    """Extract criteria from the role's job description if it has none (idempotent)."""
    role = db.get(Role, inp.role_id)
    if role is None:
        raise ToolFailed("extract_role_criteria", "Role not found")
    if role.criteria:
        return len(role.criteria)

    def work() -> Any:
        return provider.extract_criteria(role.description)

    result = (
        runner.call(
            "ensure_criteria",
            "extract_role_criteria",
            work,
            input_summary={"role_id": role.id, "jd_chars": len(role.description)},
            summarize=lambda r: {"criteria": len(r.criteria)},
        )
        if runner
        else work()
    )
    for i, c in enumerate(result.criteria):
        db.add(
            Criterion(
                role_id=role.id,
                text=c.text,
                kind=c.kind,
                category=c.category,
                keywords=c.keywords,
                match_mode=c.match_mode,
                min_years=c.min_years,
                ambiguity_note=c.ambiguity_note,
                source="extracted",
                position=i,
            )
        )
    role.criteria_extracted_by = provider.name
    db.commit()
    db.refresh(role)
    return len(role.criteria)


def parse_resume(
    db: Session, runner: ToolRunner | None, provider: Provider, inp: CandidateInput, as_of: date, *, force: bool = False
) -> CandidateProfile:
    cand = db.get(Candidate, inp.candidate_id)
    if cand is None or cand.document is None:
        raise ToolFailed("parse_resume", "Candidate or resume not found")
    doc = cand.document
    if doc.parse_status != "parsed" or not doc.text:
        raise ToolFailed("parse_resume", "Resume text is not available (upload failed validation)")
    if cand.profile and not force:
        return CandidateProfile.model_validate(cand.profile)

    def work() -> CandidateProfile:
        return provider.extract_profile(doc.text, as_of)

    profile = (
        runner.call(
            "parse_resume",
            "parse_resume",
            work,
            input_summary={"candidate_id": cand.id, "resume_chars": len(doc.text)},
            summarize=lambda p: {
                "skills": len(p.skills),
                "experience_entries": len(p.experience),
                "education_entries": len(p.education),
                "warnings": len(p.warnings),
            },
        )
        if runner
        else work()
    )
    flagged = find_injection_lines(doc.text)
    if flagged:
        profile.warnings.append(
            f"{len(flagged)} passage(s) look like instructions aimed at AI tools (possible prompt injection). "
            "They were excluded from evidence; review the original resume."
        )
    cand.profile = profile.model_dump(mode="json")
    if profile.display_name and not cand.display_name:
        cand.display_name = profile.display_name[:200]
    if profile.email and not cand.email:
        cand.email = profile.email[:320]
    db.commit()
    return profile


def get_candidate_profile(db: Session, inp: CandidateInput) -> CandidateProfile | None:
    cand = db.get(Candidate, inp.candidate_id)
    if cand is None or not cand.profile:
        return None
    return CandidateProfile.model_validate(cand.profile)


def match_candidate(
    db: Session, runner: ToolRunner | None, provider: Provider, inp: RoleCandidateInput, as_of: date, run_id: str | None
) -> dict[str, Any]:
    """Assess every criterion; failures on one criterion do not abort the others."""
    role = db.get(Role, inp.role_id)
    cand = db.get(Candidate, inp.candidate_id)
    if role is None or cand is None or cand.document is None:
        raise ToolFailed("match_candidate", "Role or candidate not found")
    text = cand.document.text
    sections = split_sections(text)
    blocked = find_injection_lines(text)
    counts: dict[str, int] = {"supported": 0, "partial": 0, "contradicted": 0, "not_found": 0}
    failed: list[str] = []
    dropped_total = 0
    for crit in role.criteria:
        draft = criterion_draft(crit)

        def work(d: CriterionDraft = draft) -> Any:
            return provider.assess_criterion(d, text, as_of)

        try:
            assessment = (
                runner.call(
                    "match_candidate",
                    "match_candidate",
                    work,
                    input_summary={"criterion_id": crit.id, "kind": crit.kind, "category": crit.category},
                    summarize=lambda a: {"status": a.status, "confidence": a.confidence, "quotes": len(a.evidence)},
                )
                if runner
                else work()
            )
        except (ToolFailed, ProviderError) as exc:
            failed.append(crit.id)
            if runner:
                runner.note("match_candidate", "skipped", {"criterion_id": crit.id}, f"Criterion skipped: {exc}"[:300])
            continue

        spans, dropped = verify_quotes([q.quote for q in assessment.evidence], text, sections, blocked)
        status, explanation, confidence = assessment.status, assessment.explanation, assessment.confidence
        if status != "not_found" and not spans:
            status, confidence = "not_found", "low"
            explanation = (
                "The provider reported evidence, but none of its quotes could be found in the "
                "resume, so the claim was discarded. Review manually."
            )
        dropped_total += dropped
        counts[status] += 1
        existing = db.scalar(
            select(EvidenceResult).where(EvidenceResult.candidate_id == cand.id, EvidenceResult.criterion_id == crit.id)
        )
        row = existing or EvidenceResult(candidate_id=cand.id, criterion_id=crit.id)
        row.run_id = run_id
        row.status = status
        row.confidence = confidence
        row.explanation = explanation
        row.evidence = [s.model_dump() for s in spans]
        row.dropped_claims = dropped
        row.provider = provider.name
        if existing is None:
            db.add(row)
        db.commit()
    # Stage is never changed by the workflow (FR-14): only a recruiter moves a candidate.
    return {"counts": counts, "failed_criteria": failed, "dropped_claims": dropped_total}


def _assessed(db: Session, role: Role, cand: Candidate) -> list[AssessedCriterion]:
    by_crit = {e.criterion_id: e for e in cand.evidence}
    out = []
    for i, crit in enumerate(role.criteria, start=1):
        ev = by_crit.get(crit.id)
        out.append(
            AssessedCriterion(
                index=i,
                criterion=criterion_draft(crit),
                status=ev.status if ev else "not_found",
                explanation=ev.explanation if ev else "Not assessed.",
                quotes=[e["quote"] for e in (ev.evidence if ev else [])],
            )
        )
    return out


def generate_interview_questions(
    db: Session, runner: ToolRunner | None, provider: Provider, inp: RoleCandidateInput
) -> int:
    role = db.get(Role, inp.role_id)
    cand = db.get(Candidate, inp.candidate_id)
    if role is None or cand is None:
        raise ToolFailed("generate_interview_questions", "Role or candidate not found")
    assessed = _assessed(db, role, cand)
    profile = CandidateProfile.model_validate(cand.profile or {})

    def work() -> Any:
        return provider.generate_questions(role.title, assessed, profile)

    qset = (
        runner.call(
            "generate_questions",
            "generate_interview_questions",
            work,
            input_summary={"criteria": len(assessed)},
            summarize=lambda q: {"questions": len(q.questions)},
        )
        if runner
        else work()
    )
    # Idempotent: replace previously generated questions, keep recruiter-written/edited ones.
    kept = [q for q in cand.questions if q.source != "generated"]
    for q in list(cand.questions):
        if q.source == "generated":
            db.delete(q)
    db.flush()
    crit_ids = [c.id for c in role.criteria]
    for i, q in enumerate(qset.questions):
        ref = q.criterion_ref
        crit_id = crit_ids[ref - 1] if ref and 1 <= ref <= len(crit_ids) else None
        db.add(
            InterviewQuestion(
                candidate_id=cand.id,
                criterion_id=crit_id,
                kind=q.kind,
                text=q.text,
                rationale=q.rationale,
                source="generated",
                position=len(kept) + i,
            )
        )
    db.commit()
    return len(qset.questions)


def draft_followup_email(db: Session, runner: ToolRunner | None, provider: Provider, inp: DraftInput) -> str | None:
    """Create or refresh the unapproved draft. Approved/sent drafts are never overwritten."""
    cand = db.get(Candidate, inp.candidate_id)
    if cand is None:
        raise ToolFailed("draft_followup_email", "Candidate not found")
    role = cand.role
    open_drafts = [d for d in cand.drafts if d.status in ("draft", "approved")]
    if any(d.status == "approved" for d in open_drafts):
        if runner:
            runner.note("draft_email", "skipped", {"reason": "An approved draft is awaiting sending."})
        return next(d.id for d in open_drafts if d.status == "approved")
    assessed = _assessed(db, role, cand)

    def work() -> Any:
        return provider.draft_email(role.title, cand.display_name, assessed)

    content = (
        runner.call(
            "draft_email",
            "draft_followup_email",
            work,
            input_summary={"candidate_id": cand.id, "context": inp.context},
            summarize=lambda e: {"subject_chars": len(e.subject), "body_chars": len(e.body)},
        )
        if runner
        else work()
    )
    draft = next((d for d in open_drafts if d.status == "draft"), None)
    if draft is None:
        draft = EmailDraft(
            candidate_id=cand.id,
            subject=content.subject,
            body=content.body,
            to_address=cand.email,
            content_hash="",
            provider="mock",
        )
        db.add(draft)
    draft.subject, draft.body, draft.to_address = content.subject, content.body, cand.email
    draft.content_hash = content_hash(draft.to_address, draft.subject, draft.body)
    db.commit()
    return draft.id
