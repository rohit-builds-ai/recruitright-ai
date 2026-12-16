"""Claude provider using typed structured outputs (Pydantic) via the Anthropic SDK.

- Structured outputs: `client.beta.messages.parse(output_format=Model)`; responses are
  validated against the Pydantic schema by the SDK.
- Refusal fallback: server-side `fallbacks="default"` is enabled; a final
  `stop_reason == "refusal"` raises a non-retryable ProviderError.
- Quotes returned by the model are verified against the resume by the caller
  (app.services.grounding); the provider is not trusted for grounding.
"""

from __future__ import annotations

import json
from datetime import date
from typing import TypeVar

import anthropic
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
)
from app.prompts import tasks
from app.providers.base import AssessedCriterion, ProviderError, Usage
from app.services.documents import split_sections
from app.services.grounding import locate

T = TypeVar("T", bound=BaseModel)
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _LLMSkill(_S):
    name: str
    quote: str


class _LLMExperience(_S):
    title: str | None
    organization: str | None
    start: str | None
    end: str | None
    years: float | None
    quote: str


class _LLMEducation(_S):
    degree: str | None
    field: str | None
    institution: str | None
    quote: str


class _LLMItem(_S):
    text: str
    quote: str


class _LLMProfile(_S):
    display_name: str | None
    email: str | None
    summary: str | None
    skills: list[_LLMSkill] = Field(max_length=60)
    experience: list[_LLMExperience] = Field(max_length=20)
    education: list[_LLMEducation] = Field(max_length=10)
    projects: list[_LLMItem] = Field(max_length=12)
    certifications: list[_LLMItem] = Field(max_length=12)
    total_years_experience: float | None
    warnings: list[str] = Field(max_length=12)


class AnthropicProvider:
    is_demo = False

    def __init__(self, model: str, api_key: str | None, timeout: float) -> None:
        self.model = model
        self.name = f"anthropic:{model}"
        self.usage = Usage()
        self._client = (
            anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=1)
            if api_key
            else anthropic.Anthropic(timeout=timeout, max_retries=1)
        )

    # ------------------------------------------------------------------ core call
    def _parse(self, prompt: str, schema: type[T], max_tokens: int = 16000) -> T:
        try:
            response = self._client.beta.messages.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=tasks.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise ProviderError("Anthropic authentication failed; check ANTHROPIC_API_KEY.", retryable=False) from exc
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError("Anthropic credentials lack permission for this model.", retryable=False) from exc
        except anthropic.BadRequestError as exc:
            raise ProviderError(f"Model request rejected: {exc.message}"[:300], retryable=False) from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError("Model provider rate limit reached.") from exc
        except anthropic.APITimeoutError as exc:
            raise ProviderError("Model provider timed out.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Model provider error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the model provider.") from exc
        except anthropic.AnthropicError as exc:  # e.g. missing credentials
            raise ProviderError(f"Model provider unavailable: {type(exc).__name__}", retryable=False) from exc

        u = response.usage
        self.usage.add(Usage(input_tokens=u.input_tokens or 0, output_tokens=u.output_tokens or 0, calls=1))
        if response.stop_reason == "refusal":
            raise ProviderError("The model declined this request.", retryable=False)
        if response.stop_reason == "max_tokens":
            raise ProviderError("Model output was truncated.")
        parsed = response.parsed_output
        if parsed is None:
            raise ProviderError("Model returned output that did not match the schema.")
        return parsed

    # ------------------------------------------------------------------ tasks
    def extract_criteria(self, job_description: str) -> CriteriaExtraction:
        return self._parse(tasks.EXTRACT_CRITERIA.format(job_description=job_description), CriteriaExtraction)

    def extract_profile(self, resume_text: str, as_of: date) -> CandidateProfile:
        raw = self._parse(tasks.EXTRACT_PROFILE.format(resume=resume_text, as_of=as_of.isoformat()), _LLMProfile)
        sections = split_sections(resume_text)
        warnings = list(raw.warnings)
        dropped = 0

        def span(q: str):  # type: ignore[no-untyped-def]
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
            warnings=warnings,
        )
        if dropped:
            profile.warnings.append(
                f"{dropped} extracted item(s) were removed because their quote was not found in the resume."
            )
        return profile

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
