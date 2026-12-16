"""Deterministic demo provider: no network, no API key, same input -> same output.

Output from this provider is labelled "Demo provider (deterministic rules)" in
the UI. It is a transparent rules engine, not a language model.
"""

from __future__ import annotations

from datetime import date

from app.domain import (
    CandidateProfile,
    CriteriaExtraction,
    CriterionAssessment,
    CriterionDraft,
    EmailContent,
    QuestionDraft,
    QuestionSet,
)
from app.providers.base import AssessedCriterion, Usage
from app.services import rules


def _short(quote: str, limit: int = 90) -> str:
    q = " ".join(quote.split())
    return q if len(q) <= limit else q[: limit - 1].rstrip() + "…"


class DemoProvider:
    name = "demo-rules-v1"
    is_demo = True

    def __init__(self) -> None:
        self.usage = Usage()

    def extract_criteria(self, job_description: str) -> CriteriaExtraction:
        return rules.extract_criteria(job_description)

    def extract_profile(self, resume_text: str, as_of: date) -> CandidateProfile:
        return rules.extract_profile(resume_text, as_of)

    def assess_criterion(self, criterion: CriterionDraft, resume_text: str, as_of: date) -> CriterionAssessment:
        return rules.assess(criterion, resume_text, as_of)

    def generate_questions(
        self, role_title: str, assessed: list[AssessedCriterion], profile: CandidateProfile
    ) -> QuestionSet:
        ordered = sorted(assessed, key=lambda a: (a.criterion.kind != "must", a.index))
        out: list[QuestionDraft] = []
        for a in ordered:
            topic = ", ".join(a.criterion.keywords) or a.criterion.text
            if a.status == "supported" and a.quotes:
                out.append(
                    QuestionDraft(
                        kind="project" if a.criterion.category in ("skill", "experience") else "technical",
                        text=f'Your resume says: "{_short(a.quotes[0])}". Walk me through a specific '
                        f"problem you solved there with {topic}. What trade-offs did you make?",
                        rationale="Verifies depth behind supporting evidence for this criterion.",
                        criterion_ref=a.index,
                    )
                )
            elif a.status == "partial":
                out.append(
                    QuestionDraft(
                        kind="gap",
                        text=f"This role asks for: {a.criterion.text}. Your resume shows some related "
                        f"experience. Can you describe your hands-on work with {topic} in more detail?",
                        rationale=f"Evidence is partial: {a.explanation}",
                        criterion_ref=a.index,
                    )
                )
            elif a.status == "contradicted":
                out.append(
                    QuestionDraft(
                        kind="gap",
                        text=f"The role requires {topic}. How would you approach getting productive "
                        "with it in your first months, and what related experience would you draw on?",
                        rationale="The resume states limited experience here; explores transferable skills.",
                        criterion_ref=a.index,
                    )
                )
            else:
                out.append(
                    QuestionDraft(
                        kind="gap",
                        text=f"The role calls for: {a.criterion.text}. The resume doesn't mention this. "
                        f"What experience, if any, do you have with {topic}?",
                        rationale="No evidence found; missing information is not a negative finding.",
                        criterion_ref=a.index,
                    )
                )
        out = out[:8]
        out.append(
            QuestionDraft(
                kind="behavioral",
                text="Tell me about a time requirements changed late in a project. What did you do, "
                "and what was the outcome?",
                rationale="Standard behavioral question; same for every candidate for consistency.",
            )
        )
        out.append(
            QuestionDraft(
                kind="behavioral",
                text=f"What would you want to learn or improve in your first 90 days as a {role_title}?",
                rationale="Standard behavioral question; same for every candidate for consistency.",
            )
        )
        return QuestionSet(questions=out)

    def draft_email(
        self, role_title: str, candidate_name: str | None, assessed: list[AssessedCriterion]
    ) -> EmailContent:
        greeting = f"Hi {candidate_name.split()[0]}," if candidate_name else "Hello,"
        gaps = [a for a in assessed if a.criterion.kind == "must" and a.status in ("not_found", "partial")]
        lines = [
            greeting,
            "",
            f"Thank you for applying for the {role_title} position. We have reviewed your "
            "application and would like to schedule a conversation to learn more about your experience.",
        ]
        if gaps:
            lines += ["", "In particular, we'd like to hear more about:"]
            lines += [f"- {a.criterion.text}" for a in gaps[:4]]
        lines += [
            "",
            "Could you share a few times that work for a 45-minute call over the next week?",
            "",
            "Best regards,",
            "[Your name]",
        ]
        return EmailContent(subject=f"Next steps: {role_title}", body="\n".join(lines))
