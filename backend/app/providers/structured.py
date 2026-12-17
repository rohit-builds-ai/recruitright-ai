"""Shared task logic for LLM providers that return schema-validated JSON.

Subclasses implement only `_parse(prompt, schema, max_tokens)`. Everything else (prompts, the
LLM-facing profile schema, and grounding the profile's quotes against the resume) lives here,
so every live provider behaves the same way and is verified the same way.
"""

from __future__ import annotations

import json
from datetime import date
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.domain import (
    CandidateProfile,
    CriteriaExtraction,
    CriterionAssessment,
    CriterionDraft,
    EducationItem,
    EmailContent,
    ExperienceItem,
    QuestionSet,
    SimpleItem,
    SkillItem,
    SourceSpan,
)
from app.prompts import tasks
from app.providers.base import AssessedCriterion, Usage
from app.services.documents import split_sections
from app.services.grounding import locate

T = TypeVar("T", bound=BaseModel)


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LLMSkill(_S):
    name: str
    quote: str


class LLMExperience(_S):
    title: str | None
    organization: str | None
    start: str | None
    end: str | None
    years: float | None
    quote: str


class LLMEducation(_S):
    degree: str | None
    field: str | None
    institution: str | None
    quote: str


class LLMItem(_S):
    text: str
    quote: str


class LLMProfile(_S):
    display_name: str | None
    email: str | None
    summary: str | None
    skills: list[LLMSkill] = Field(max_length=60)
    experience: list[LLMExperience] = Field(max_length=20)
    education: list[LLMEducation] = Field(max_length=10)
    projects: list[LLMItem] = Field(max_length=12)
    certifications: list[LLMItem] = Field(max_length=12)
    total_years_experience: float | None
    warnings: list[str] = Field(max_length=12)


def ground_profile(raw: LLMProfile, resume_text: str) -> CandidateProfile:
    """Turn the model's profile into a domain profile, dropping items whose quote is not in the resume."""
    sections = split_sections(resume_text)
    dropped = 0

    def span(q: str) -> SourceSpan | None:
        nonlocal dropped
        s = locate(q, resume_text, sections)
        if s is None:
            dropped += 1
        return s

    profile = CandidateProfile(
        display_name=raw.display_name,
        email=raw.email if raw.email and raw.email in resume_text else None,
        summary=raw.summary,
        skills=[SkillItem(name=s.name, source=sp) for s in raw.skills if (sp := span(s.quote))],
        experience=[
            ExperienceItem(
                title=e.title,
                organization=e.organization,
                start=e.start,
                end=e.end,
                years=e.years,
                source=span(e.quote),
            )
            for e in raw.experience
        ],
        education=[
            EducationItem(degree=e.degree, field=e.field, institution=e.institution, source=span(e.quote))
            for e in raw.education
        ],
        projects=[SimpleItem(text=p.text, source=sp) for p in raw.projects if (sp := span(p.quote))],
        certifications=[SimpleItem(text=c.text, source=sp) for c in raw.certifications if (sp := span(c.quote))],
        total_years_experience=raw.total_years_experience,
        warnings=list(raw.warnings),
    )
    if dropped:
        profile.warnings.append(
            f"{dropped} extracted item(s) were removed because their quote was not found in the resume."
        )
    return profile


class StructuredLLMProvider:
    """Base for live providers. Not a demo; quotes are verified by the caller and by `ground_profile`."""

    is_demo = False
    name: str
    usage: Usage

    def _parse(self, prompt: str, schema: type[T], max_tokens: int = 16000) -> T:
        raise NotImplementedError

    def extract_criteria(self, job_description: str) -> CriteriaExtraction:
        return self._parse(tasks.EXTRACT_CRITERIA.format(job_description=job_description), CriteriaExtraction)

    def extract_profile(self, resume_text: str, as_of: date) -> CandidateProfile:
        raw = self._parse(tasks.EXTRACT_PROFILE.format(resume=resume_text, as_of=as_of.isoformat()), LLMProfile)
        return ground_profile(raw, resume_text)

    def assess_criterion(self, criterion: CriterionDraft, resume_text: str, as_of: date) -> CriterionAssessment:
        prompt = tasks.ASSESS.format(
            criterion=criterion.text,
            kind=criterion.kind,
            category=criterion.category,
            keywords=", ".join(criterion.keywords) or "none",
            match_mode=criterion.match_mode,
            min_years=criterion.min_years if criterion.min_years is not None else "none",
            as_of=as_of.isoformat(),
            resume=resume_text,
        )
        return self._parse(prompt, CriterionAssessment, max_tokens=4000)

    def generate_questions(
        self, role_title: str, assessed: list[AssessedCriterion], profile: CandidateProfile
    ) -> QuestionSet:
        lines = [
            f"{a.index}: {a.criterion.kind} | {a.criterion.text} | {a.status} | {a.explanation} | "
            f"{json.dumps(a.quotes[:2])}"
            for a in assessed
        ]
        return self._parse(tasks.QUESTIONS.format(role_title=role_title, assessed="\n".join(lines)), QuestionSet)

    def draft_email(
        self, role_title: str, candidate_name: str | None, assessed: list[AssessedCriterion]
    ) -> EmailContent:
        topics = [a.criterion.text for a in assessed if a.criterion.kind == "must" and a.status != "supported"][:3]
        first = candidate_name.split()[0] if candidate_name else "there"
        return self._parse(
            tasks.EMAIL.format(role_title=role_title, first_name=first, topics="; ".join(topics) or "none"),
            EmailContent,
            max_tokens=2000,
        )
