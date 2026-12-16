"""Model-provider abstraction. Both providers return the same typed domain objects."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.domain import (
    CandidateProfile,
    CriteriaExtraction,
    CriterionAssessment,
    CriterionDraft,
    EmailContent,
    QuestionSet,
)


class ProviderError(RuntimeError):
    """A provider call failed in a way the workflow may retry or degrade around."""

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class AssessedCriterion:
    """Input to question/email generation: a criterion and its (verified) assessment."""

    index: int
    criterion: CriterionDraft
    status: str
    explanation: str
    quotes: list[str]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.calls += other.calls


class Provider(Protocol):
    name: str
    is_demo: bool
    usage: Usage

    def extract_criteria(self, job_description: str) -> CriteriaExtraction: ...

    def extract_profile(self, resume_text: str, as_of: date) -> CandidateProfile: ...

    def assess_criterion(self, criterion: CriterionDraft, resume_text: str, as_of: date) -> CriterionAssessment: ...

    def generate_questions(
        self, role_title: str, assessed: list[AssessedCriterion], profile: CandidateProfile
    ) -> QuestionSet: ...

    def draft_email(
        self,
        role_title: str,
        candidate_name: str | None,
        assessed: list[AssessedCriterion],
    ) -> EmailContent: ...
