"""Typed domain objects exchanged between services, providers and agent tools.

These are the contracts that both the deterministic demo provider and the
Anthropic provider must satisfy. Every quote is later verified against the
stored resume text (see app.services.grounding).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CriterionKind = Literal["must", "nice"]
CriterionCategory = Literal["skill", "experience", "education", "certification", "other"]
EvidenceStatus = Literal["supported", "partial", "contradicted", "not_found"]
Confidence = Literal["high", "medium", "low"]
QuestionKind = Literal["technical", "behavioral", "gap", "project"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CriterionDraft(_Strict):
    text: str = Field(min_length=2, max_length=500)
    kind: CriterionKind
    category: CriterionCategory
    keywords: list[str] = Field(default_factory=list, max_length=12)
    match_mode: Literal["all", "any"] = "all"
    min_years: float | None = Field(default=None, ge=0, le=40)
    ambiguity_note: str | None = None


class CriteriaExtraction(_Strict):
    criteria: list[CriterionDraft] = Field(max_length=30)


class SourceSpan(_Strict):
    """A verbatim quote from the resume and its character offsets in the stored text."""

    quote: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    section: str | None = None


class SkillItem(_Strict):
    name: str
    source: SourceSpan | None = None


class ExperienceItem(_Strict):
    title: str | None = None
    organization: str | None = None
    start: str | None = None
    end: str | None = None
    years: float | None = None
    source: SourceSpan | None = None


class EducationItem(_Strict):
    degree: str | None = None
    field: str | None = None
    institution: str | None = None
    source: SourceSpan | None = None


class SimpleItem(_Strict):
    text: str
    source: SourceSpan | None = None


class CandidateProfile(_Strict):
    """Structured profile. Deliberately has NO fields for age, gender, ethnicity,
    nationality, marital status, photo, or any other protected characteristic."""

    display_name: str | None = None
    email: str | None = None
    summary: str | None = None
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[SimpleItem] = Field(default_factory=list)
    certifications: list[SimpleItem] = Field(default_factory=list)
    total_years_experience: float | None = None
    warnings: list[str] = Field(default_factory=list)


class QuoteClaim(_Strict):
    quote: str = Field(description="Exact text copied from the resume, verbatim.")


class CriterionAssessment(_Strict):
    status: EvidenceStatus
    confidence: Confidence
    explanation: str = Field(max_length=800)
    evidence: list[QuoteClaim] = Field(default_factory=list, max_length=4)


class QuestionDraft(_Strict):
    kind: QuestionKind
    text: str = Field(max_length=600)
    rationale: str = Field(max_length=400)
    criterion_ref: int | None = Field(default=None, description="1-based index of the criterion this question probes.")


class QuestionSet(_Strict):
    questions: list[QuestionDraft] = Field(max_length=20)


class EmailContent(_Strict):
    subject: str = Field(max_length=200)
    body: str = Field(max_length=4000)
