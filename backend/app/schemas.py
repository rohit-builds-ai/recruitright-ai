"""API request/response contracts (mirrored by frontend/src/lib/types.ts)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain import CriterionCategory, CriterionKind

Stage = Literal["new", "reviewing", "interview", "closed"]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ErrorBody(BaseModel):
    error: dict[str, Any]


# ----------------------------------------------------------------- roles & criteria


class CriterionIn(In):
    text: str = Field(min_length=2, max_length=500)
    kind: CriterionKind = "must"
    category: CriterionCategory = "skill"
    keywords: list[str] = Field(default_factory=list, max_length=12)
    match_mode: Literal["all", "any"] = "all"
    min_years: float | None = Field(default=None, ge=0, le=40)

    @field_validator("keywords")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        out = [k.strip()[:60] for k in v if k and k.strip()]
        return list(dict.fromkeys(out))


class CriterionPatch(In):
    text: str | None = Field(default=None, min_length=2, max_length=500)
    kind: CriterionKind | None = None
    category: CriterionCategory | None = None
    keywords: list[str] | None = Field(default=None, max_length=12)
    match_mode: Literal["all", "any"] | None = None
    min_years: float | None = Field(default=None, ge=0, le=40)
    clear_min_years: bool = False


class CriterionOut(Out):
    id: str
    text: str
    kind: str
    category: str
    keywords: list[str]
    match_mode: str
    min_years: float | None
    ambiguity_note: str | None
    source: str
    position: int


class RoleIn(In):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=20, max_length=20000)
    extract_criteria: bool = True


class RolePatch(In):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=20000)
    status: Literal["open", "closed"] | None = None


class RoleSummary(Out):
    id: str
    title: str
    status: str
    is_synthetic: bool
    created_at: datetime
    candidate_count: int = 0
    must_count: int = 0
    nice_count: int = 0


class RoleDetail(RoleSummary):
    description: str
    criteria: list[CriterionOut]
    criteria_extracted_by: str | None


# ----------------------------------------------------------------- candidates


class Coverage(BaseModel):
    must_total: int
    must_supported: int
    must_partial: int
    must_missing: int
    nice_total: int
    nice_supported: int
    assessed: bool


class DocumentOut(Out):
    id: str
    original_filename: str
    file_type: str
    size_bytes: int
    page_count: int | None
    parse_status: str
    parse_error: str | None
    created_at: datetime


class CandidateSummary(Out):
    id: str
    role_id: str
    display_name: str | None
    stage: str
    is_synthetic: bool
    created_at: datetime
    parse_status: str | None = None
    coverage: Coverage | None = None
    last_run_status: str | None = None


class EvidenceOut(Out):
    id: str
    criterion_id: str
    status: str
    confidence: str
    explanation: str
    evidence: list[dict[str, Any]]
    dropped_claims: int
    provider: str
    run_id: str | None
    created_at: datetime


class QuestionOut(Out):
    id: str
    criterion_id: str | None
    kind: str
    text: str
    rationale: str
    source: str
    position: int


class QuestionIn(In):
    text: str = Field(min_length=5, max_length=600)
    kind: Literal["technical", "behavioral", "gap", "project"] = "technical"
    criterion_id: str | None = None


class QuestionPatch(In):
    text: str | None = Field(default=None, min_length=5, max_length=600)
    kind: Literal["technical", "behavioral", "gap", "project"] | None = None


class DraftOut(Out):
    id: str
    candidate_id: str
    to_address: str | None
    subject: str
    body: str
    status: str
    content_hash: str
    approved_by: str | None
    approved_at: datetime | None
    sent_at: datetime | None
    send_receipt: str | None
    provider: str
    created_at: datetime
    updated_at: datetime


class DraftPatch(In):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=4000)


class ApproveIn(In):
    expected_hash: str = Field(min_length=64, max_length=64)


class RunEventOut(Out):
    seq: int
    node: str
    tool: str | None
    status: str
    attempt: int
    duration_ms: int
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    error: str | None
    created_at: datetime


class RunOut(Out):
    id: str
    candidate_id: str
    role_id: str
    status: str
    provider: str
    steps: int
    max_steps: int
    summary: dict[str, Any] | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class RunDetail(RunOut):
    events: list[RunEventOut]


class CandidateDetail(CandidateSummary):
    email: str | None
    profile: dict[str, Any] | None
    document: DocumentOut | None
    evidence: list[EvidenceOut]
    questions: list[QuestionOut]
    drafts: list[DraftOut]
    runs: list[RunOut]
    role_title: str


class CandidatePatch(In):
    stage: Stage | None = None
    email: str | None = Field(default=None, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UploadResult(BaseModel):
    filename: str
    ok: bool
    candidate_id: str | None = None
    error_code: str | None = None
    message: str | None = None
    warnings: list[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    results: list[UploadResult]


class AuditOut(Out):
    id: str
    actor: str
    action: str
    entity_type: str
    entity_id: str | None
    detail: dict[str, Any]
    created_at: datetime


class DashboardOut(BaseModel):
    open_roles: int
    candidates: int
    awaiting_review: int
    pending_approvals: int
    runs_last_7_days: int
    failed_runs_last_7_days: int
    stage_counts: dict[str, int]
    recent_runs: list[RunOut]
    recent_activity: list[AuditOut]
    provider: dict[str, Any]
