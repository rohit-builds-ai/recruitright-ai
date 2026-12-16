from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import Candidate, InterviewQuestion, Role, Run
from app.schemas import (
    CandidateDetail,
    CandidatePatch,
    CandidateSummary,
    DocumentOut,
    DraftOut,
    EvidenceOut,
    QuestionIn,
    QuestionOut,
    QuestionPatch,
    RunOut,
    UploadResponse,
    UploadResult,
)
from app.security import client_key, limiter, require_auth
from app.services import audit
from app.services.candidates import coverage, delete_candidate, ingest_resume
from app.services.runs import RunConflict, create_run, run_in_background

router = APIRouter(prefix="/api", tags=["candidates"])
MAX_FILES_PER_UPLOAD = 25


def _cand(db: Session, candidate_id: str) -> Candidate:
    cand = db.get(Candidate, candidate_id)
    if cand is None:
        raise HTTPException(404, "Candidate not found")
    return cand


def _summary(cand: Candidate) -> CandidateSummary:
    last = max(cand.runs, key=lambda r: r.started_at, default=None)
    return CandidateSummary(
        id=cand.id,
        role_id=cand.role_id,
        display_name=cand.display_name,
        stage=cand.stage,
        is_synthetic=cand.is_synthetic,
        created_at=cand.created_at,
        parse_status=cand.document.parse_status if cand.document else None,
        coverage=coverage(cand.role, cand),
        last_run_status=last.status if last else None,
    )


@router.post("/roles/{role_id}/candidates", response_model=UploadResponse, status_code=201)
async def upload_resumes(
    role_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> UploadResponse:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    if len(files) > MAX_FILES_PER_UPLOAD:
        raise HTTPException(413, f"Upload at most {MAX_FILES_PER_UPLOAD} files at a time.")
    limiter.check("upload", client_key(request), settings.upload_rate_limit_per_minute)
    limit = int(settings.max_resume_mb * 1024 * 1024)
    results: list[UploadResult] = []
    for f in files:
        data = await f.read(limit + 1)
        results.append(ingest_resume(db, settings, role, f.filename or "resume", data, actor=actor))
        await f.close()
    return UploadResponse(results=results)


@router.get("/roles/{role_id}/candidates", response_model=list[CandidateSummary])
def search_candidates(
    role_id: str,
    stage: Literal["new", "reviewing", "interview", "closed"] | None = None,
    criterion_id: str | None = None,
    evidence_status: Literal["supported", "partial", "contradicted", "not_found"] | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_auth),
) -> list[CandidateSummary]:
    """List/filter candidates. Order is upload order, never a score-based ranking."""
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    cands = sorted(role.candidates, key=lambda c: c.created_at)
    if stage:
        cands = [c for c in cands if c.stage == stage]
    if criterion_id and evidence_status:
        cands = [
            c for c in cands if any(e.criterion_id == criterion_id and e.status == evidence_status for e in c.evidence)
        ]
    return [_summary(c) for c in cands]


@router.get("/candidates/{candidate_id}", response_model=CandidateDetail)
def get_candidate(candidate_id: str, db: Session = Depends(get_db), _: str = Depends(require_auth)) -> CandidateDetail:
    cand = _cand(db, candidate_id)
    return CandidateDetail(
        **_summary(cand).model_dump(),
        email=cand.email,
        profile=cand.profile,
        document=DocumentOut.model_validate(cand.document) if cand.document else None,
        evidence=[EvidenceOut.model_validate(e) for e in cand.evidence],
        questions=[QuestionOut.model_validate(q) for q in cand.questions],
        drafts=[DraftOut.model_validate(d) for d in sorted(cand.drafts, key=lambda d: d.created_at, reverse=True)],
        runs=[RunOut.model_validate(r) for r in sorted(cand.runs, key=lambda r: r.started_at, reverse=True)],
        role_title=cand.role.title,
    )


@router.get("/candidates/{candidate_id}/resume-text")
def resume_text(candidate_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> dict[str, str]:
    """Extracted resume text, used by the UI to highlight evidence spans in context."""
    cand = _cand(db, candidate_id)
    if cand.document is None:
        raise HTTPException(404, "No resume for this candidate")
    return {"text": cand.document.text}


@router.patch("/candidates/{candidate_id}", response_model=CandidateSummary)
def update_candidate(
    candidate_id: str, body: CandidatePatch, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> CandidateSummary:
    """Stage changes are always a recruiter action; the system never moves a candidate to 'closed'."""
    cand = _cand(db, candidate_id)
    if body.stage:
        audit.record(db, actor, "candidate.stage_changed", "candidate", cand.id, frm=cand.stage, to=body.stage)
        cand.stage = body.stage
    if body.email:
        cand.email = body.email
        for d in cand.drafts:
            if d.status in ("draft", "approved"):
                from app.services.approvals import update_draft

                d.to_address = body.email
                update_draft(db, d, subject=d.subject, body=d.body, actor=actor)
        audit.record(db, actor, "candidate.email_updated", "candidate", cand.id)
    db.commit()
    return _summary(cand)


@router.delete("/candidates/{candidate_id}", status_code=204)
def remove_candidate(
    candidate_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> None:
    delete_candidate(db, settings, _cand(db, candidate_id), actor=actor)


# ----------------------------------------------------------------- runs


@router.post("/candidates/{candidate_id}/runs", response_model=RunOut, status_code=202)
def start_run(
    candidate_id: str,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> RunOut:
    limiter.check("runs", client_key(request), settings.run_rate_limit_per_minute)
    cand = _cand(db, candidate_id)
    if cand.document is None or cand.document.parse_status != "parsed":
        raise HTTPException(422, "This candidate has no readable resume.")
    try:
        run = create_run(db, settings, cand)
    except RunConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    audit.record(db, actor, "run.started", "run", run.id, candidate_id=cand.id)
    db.commit()
    background.add_task(run_in_background, run.id, settings, actor)
    return RunOut.model_validate(run)


@router.post("/roles/{role_id}/runs", response_model=list[RunOut], status_code=202)
def start_role_runs(
    role_id: str,
    request: Request,
    background: BackgroundTasks,
    only_new: bool = True,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> list[RunOut]:
    limiter.check("runs", client_key(request), settings.run_rate_limit_per_minute)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    runs: list[Run] = []
    for cand in sorted(role.candidates, key=lambda c: c.created_at):
        if cand.document is None or cand.document.parse_status != "parsed":
            continue
        if only_new and cand.evidence:
            continue
        try:
            runs.append(create_run(db, settings, cand))
        except RunConflict:
            continue
    for run in runs:
        background.add_task(run_in_background, run.id, settings, actor)
    audit.record(db, actor, "run.batch_started", "role", role.id, runs=len(runs))
    db.commit()
    return [RunOut.model_validate(r) for r in runs]


# ----------------------------------------------------------------- interview questions


@router.post("/candidates/{candidate_id}/questions", response_model=QuestionOut, status_code=201)
def add_question(
    candidate_id: str, body: QuestionIn, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> QuestionOut:
    cand = _cand(db, candidate_id)
    if len(cand.questions) >= 40:
        raise HTTPException(422, "Too many questions for one candidate (max 40).")
    q = InterviewQuestion(
        candidate_id=cand.id,
        criterion_id=body.criterion_id,
        kind=body.kind,
        text=body.text,
        rationale="Added by recruiter.",
        source="recruiter",
        position=len(cand.questions),
    )
    db.add(q)
    audit.record(db, actor, "question.added", "candidate", cand.id)
    db.commit()
    return QuestionOut.model_validate(q)


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def edit_question(
    question_id: str, body: QuestionPatch, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> QuestionOut:
    q = db.get(InterviewQuestion, question_id)
    if q is None:
        raise HTTPException(404, "Question not found")
    if body.text is not None:
        q.text = body.text
    if body.kind is not None:
        q.kind = body.kind
    if q.source == "generated":
        q.source = "edited"
    audit.record(db, actor, "question.edited", "candidate", q.candidate_id)
    db.commit()
    return QuestionOut.model_validate(q)


@router.delete("/questions/{question_id}", status_code=204)
def delete_question(question_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> None:
    q = db.get(InterviewQuestion, question_id)
    if q is None:
        raise HTTPException(404, "Question not found")
    audit.record(db, actor, "question.deleted", "candidate", q.candidate_id)
    db.delete(q)
    db.commit()


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), _: str = Depends(require_auth)):  # type: ignore[no-untyped-def]
    from app.schemas import RunDetail

    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    return RunDetail.model_validate(run)


@router.get("/runs", response_model=list[RunOut])
def list_runs(
    candidate_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: str = Depends(require_auth),
) -> list[RunOut]:
    q = select(Run).order_by(Run.started_at.desc()).limit(limit)
    if candidate_id:
        q = q.where(Run.candidate_id == candidate_id)
    return [RunOut.model_validate(r) for r in db.scalars(q).all()]
