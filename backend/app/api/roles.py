from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import tools
from app.agent.runner import ToolFailed
from app.config import Settings, get_settings
from app.db import get_db
from app.models import Criterion, Role
from app.providers import ProviderError, get_provider
from app.schemas import CriterionIn, CriterionOut, CriterionPatch, RoleDetail, RoleIn, RolePatch, RoleSummary
from app.security import require_auth
from app.services import audit

router = APIRouter(prefix="/api", tags=["roles"])


def _role(db: Session, role_id: str) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    return role


def _summary(role: Role) -> RoleSummary:
    return RoleSummary(
        id=role.id,
        title=role.title,
        status=role.status,
        is_synthetic=role.is_synthetic,
        created_at=role.created_at,
        candidate_count=len(role.candidates),
        must_count=sum(1 for c in role.criteria if c.kind == "must"),
        nice_count=sum(1 for c in role.criteria if c.kind == "nice"),
    )


def _detail(role: Role) -> RoleDetail:
    return RoleDetail(
        **_summary(role).model_dump(),
        description=role.description,
        criteria=[CriterionOut.model_validate(c) for c in role.criteria],
        criteria_extracted_by=role.criteria_extracted_by,
    )


@router.get("/roles", response_model=list[RoleSummary])
def list_roles(
    status: str | None = Query(default=None, pattern="^(open|closed)$"),
    db: Session = Depends(get_db),
    _: str = Depends(require_auth),
) -> list[RoleSummary]:
    q = select(Role).order_by(Role.created_at.desc())
    if status:
        q = q.where(Role.status == status)
    return [_summary(r) for r in db.scalars(q).all()]


@router.post("/roles", response_model=RoleDetail, status_code=201)
def create_role(
    body: RoleIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> RoleDetail:
    role = Role(title=body.title, description=body.description)
    db.add(role)
    audit.record(db, actor, "role.created", "role", None, title_chars=len(body.title))
    db.commit()
    if body.extract_criteria:
        try:
            tools.extract_role_criteria(db, None, get_provider(settings), tools.RoleInput(role_id=role.id))
        except (ProviderError, ToolFailed) as exc:
            # Role is still created; recruiter can add criteria manually or retry extraction.
            audit.record(db, actor, "criteria.extraction_failed", "role", role.id, reason=str(exc)[:200])
            db.commit()
    db.refresh(role)
    return _detail(role)


@router.get("/roles/{role_id}", response_model=RoleDetail)
def get_role(role_id: str, db: Session = Depends(get_db), _: str = Depends(require_auth)) -> RoleDetail:
    return _detail(_role(db, role_id))


@router.patch("/roles/{role_id}", response_model=RoleDetail)
def update_role(
    role_id: str, body: RolePatch, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> RoleDetail:
    role = _role(db, role_id)
    for field in ("title", "description", "status"):
        val = getattr(body, field)
        if val is not None:
            setattr(role, field, val)
    audit.record(db, actor, "role.updated", "role", role.id, fields=sorted(body.model_dump(exclude_none=True)))
    db.commit()
    return _detail(role)


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(
    role_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> None:
    from app.services.candidates import delete_candidate

    role = _role(db, role_id)
    for cand in list(role.candidates):
        delete_candidate(db, settings, cand, actor=actor)
    db.refresh(role)
    audit.record(db, actor, "role.deleted", "role", role.id)
    db.delete(role)
    db.commit()


@router.post("/roles/{role_id}/extract-criteria", response_model=RoleDetail)
def re_extract(
    role_id: str,
    replace: bool = False,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_auth),
) -> RoleDetail:
    """Extract criteria from the description. With replace=true, extracted (not recruiter) criteria are replaced."""
    role = _role(db, role_id)
    if replace:
        for c in list(role.criteria):
            if c.source == "extracted":
                db.delete(c)
        db.commit()
        db.refresh(role)
    if role.criteria:
        raise HTTPException(409, "Role already has criteria. Use replace=true to re-extract.")
    try:
        tools.extract_role_criteria(db, None, get_provider(settings), tools.RoleInput(role_id=role.id))
    except (ProviderError, ToolFailed) as exc:
        raise HTTPException(502, f"Criteria extraction failed: {exc}") from exc
    audit.record(db, actor, "criteria.extracted", "role", role.id, count=len(role.criteria))
    db.commit()
    db.refresh(role)
    return _detail(role)


@router.post("/roles/{role_id}/criteria", response_model=CriterionOut, status_code=201)
def add_criterion(
    role_id: str, body: CriterionIn, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> CriterionOut:
    role = _role(db, role_id)
    if len(role.criteria) >= 30:
        raise HTTPException(422, "A role can have at most 30 criteria.")
    c = Criterion(role_id=role.id, source="recruiter", position=len(role.criteria), **body.model_dump())
    db.add(c)
    audit.record(db, actor, "criterion.added", "role", role.id)
    db.commit()
    return CriterionOut.model_validate(c)


@router.patch("/criteria/{criterion_id}", response_model=CriterionOut)
def update_criterion(
    criterion_id: str, body: CriterionPatch, db: Session = Depends(get_db), actor: str = Depends(require_auth)
) -> CriterionOut:
    c = db.get(Criterion, criterion_id)
    if c is None:
        raise HTTPException(404, "Criterion not found")
    data = body.model_dump(exclude_none=True, exclude={"clear_min_years"})
    for k, v in data.items():
        setattr(c, k, v)
    if body.clear_min_years:
        c.min_years = None
    if data or body.clear_min_years:
        c.source = "recruiter"
        c.ambiguity_note = None
    audit.record(db, actor, "criterion.edited", "role", c.role_id, criterion_id=c.id)
    db.commit()
    return CriterionOut.model_validate(c)


@router.delete("/criteria/{criterion_id}", status_code=204)
def delete_criterion(criterion_id: str, db: Session = Depends(get_db), actor: str = Depends(require_auth)) -> None:
    c = db.get(Criterion, criterion_id)
    if c is None:
        raise HTTPException(404, "Criterion not found")
    audit.record(db, actor, "criterion.deleted", "role", c.role_id, criterion_id=c.id)
    db.delete(c)
    db.commit()
