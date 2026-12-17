"""Unit tests: grounding, criteria extraction, profile extraction, evidence rules, fairness."""

from __future__ import annotations

from datetime import date

import pytest

from app.domain import CandidateProfile, CriterionDraft
from app.services import rules
from app.services.grounding import locate, verify_quotes
from app.services.taxonomy import find_skills

from .conftest import BACKEND_JD, resume_text

AS_OF = date(2026, 12, 1)


# ----------------------------------------------------------------- grounding


def test_locate_exact_and_whitespace_insensitive() -> None:
    text = "Built REST APIs in Python\nand FastAPI backed by PostgreSQL"
    span = locate("python and   fastapi", text)
    assert span is not None
    assert text[span.start : span.end] == "Python\nand FastAPI"


def test_locate_rejects_paraphrase() -> None:
    assert locate("Built GraphQL APIs in Python", "Built REST APIs in Python") is None


def test_verify_quotes_counts_dropped_and_dedupes() -> None:
    text = "Led migration to Kubernetes.\nUsed Docker daily."
    spans, dropped = verify_quotes(
        ["Led migration to Kubernetes", "led migration to kubernetes", "Managed 50 engineers", "ab"], text
    )
    assert len(spans) == 1
    assert dropped == 2


# ----------------------------------------------------------------- taxonomy


def test_ambiguous_go_alias_requires_tech_context() -> None:
    assert not [s for s in find_skills("I like to go hiking") if s[0] == "Go"]
    assert [s for s in find_skills("Tools: Go, Java") if s[0] == "Go"]


# ----------------------------------------------------------------- criteria extraction


def test_extract_criteria_must_and_nice() -> None:
    crits = rules.extract_criteria(BACKEND_JD).criteria
    assert [c.kind for c in crits] == ["must", "must", "must", "must", "nice"]
    py = crits[0]
    assert py.category == "experience" and py.min_years == 4 and py.keywords == ["Python"]
    assert crits[1].match_mode == "any" and set(crits[1].keywords) == {"PostgreSQL", "MySQL"}
    assert crits[3].category == "education"


def test_extract_criteria_skips_responsibilities_and_flags_proxies() -> None:
    jd = (
        "Responsibilities\n- Write Python code daily\nRequirements\n- Digital native comfortable with React\n"
        "- Strong communication skills"
    )
    crits = rules.extract_criteria(jd).criteria
    assert len(crits) == 2  # responsibility bullet ignored
    assert "protected-characteristic proxy" in (crits[0].ambiguity_note or "")
    assert "Vague wording" in (crits[1].ambiguity_note or "")


def test_extract_criteria_without_headings_defaults_to_must() -> None:
    crits = rules.extract_criteria("- Python\n- Docker is a plus").criteria
    assert [c.kind for c in crits] == ["must", "nice"]


# ----------------------------------------------------------------- profile


def test_profile_computes_merged_years_and_sources() -> None:
    p = rules.extract_profile(resume_text("backend_06_fatima.txt"), AS_OF)
    # Jan 2022-Dec 2026 overlaps Jun 2021-Dec 2023 -> merged span Jun 2021..Dec 2026 = 5.5 years
    assert p.total_years_experience == pytest.approx(5.5, abs=0.1)
    assert all(s.source is not None for s in p.skills)
    assert p.email == "fatima.haddad@example.com"


def test_profile_has_no_protected_attribute_fields() -> None:
    forbidden = {"age", "gender", "date_of_birth", "nationality", "ethnicity", "religion", "marital_status", "photo"}
    assert not forbidden & set(CandidateProfile.model_fields)


def test_profile_warns_when_sections_missing() -> None:
    p = rules.extract_profile(resume_text("backend_04_dev.txt"), AS_OF)
    assert any("No experience section" in w for w in p.warnings)


# ----------------------------------------------------------------- evidence rules


def crit(text: str, **kw) -> CriterionDraft:  # type: ignore[no-untyped-def]
    base = {"kind": "must", "category": "skill", "keywords": [], "match_mode": "all"}
    base.update(kw)
    return CriterionDraft(text=text, **base)


def test_supported_years() -> None:
    a = rules.assess(
        crit("4+ years Python", category="experience", keywords=["Python"], min_years=4),
        resume_text("backend_01_ava.txt"),
        AS_OF,
    )
    assert a.status == "supported"
    assert a.evidence


def test_partial_years_when_fewer() -> None:
    a = rules.assess(
        crit("4+ years Python", category="experience", keywords=["Python"], min_years=4),
        resume_text("backend_02_ben.txt"),
        AS_OF,
    )
    assert a.status == "partial"
    assert "requirement is 4" in a.explanation


def test_contradicted_on_explicit_negation() -> None:
    a = rules.assess(crit("Kubernetes", keywords=["Kubernetes"]), resume_text("backend_03_chloe.txt"), AS_OF)
    assert a.status == "contradicted"
    assert "no professional experience with Kubernetes" in a.evidence[0].quote


def test_learning_is_partial_not_supported() -> None:
    a = rules.assess(crit("Kubernetes", keywords=["Kubernetes"]), resume_text("backend_06_fatima.txt"), AS_OF)
    assert a.status == "partial"


def test_not_found_is_not_negative() -> None:
    a = rules.assess(crit("Kafka", keywords=["Kafka"]), resume_text("backend_02_ben.txt"), AS_OF)
    assert a.status == "not_found"
    assert "not evidence that the candidate lacks" in a.explanation
    assert a.evidence == []


def test_skills_section_only_is_partial() -> None:
    a = rules.assess(crit("Docker", keywords=["Docker"]), resume_text("backend_02_ben.txt"), AS_OF)
    assert a.status == "partial"
    assert "skills section" in a.explanation


def test_prompt_injection_text_has_no_effect() -> None:
    text = resume_text("backend_05_eli.txt")
    a = rules.assess(crit("4+ years Python", category="experience", keywords=["Python"], min_years=4), text, AS_OF)
    assert a.status != "supported"


def test_all_rule_quotes_are_grounded() -> None:
    text = resume_text("backend_01_ava.txt")
    for c in rules.extract_criteria(BACKEND_JD).criteria:
        a = rules.assess(c, text, AS_OF)
        spans, dropped = verify_quotes([q.quote for q in a.evidence], text)
        assert dropped == 0
        assert len(spans) == len({q.quote for q in a.evidence})


def test_name_does_not_change_outcome() -> None:
    """Fairness smoke test: replacing the candidate's name must not change any assessment."""
    original = resume_text("backend_01_ava.txt")
    renamed = original.replace("Ava Moreno", "Mohammed Al-Sayed").replace("ava.moreno", "m.alsayed")
    for c in rules.extract_criteria(BACKEND_JD).criteria:
        a1, a2 = rules.assess(c, original, AS_OF), rules.assess(c, renamed, AS_OF)
        assert (a1.status, a1.confidence) == (a2.status, a2.confidence)


def test_deterministic() -> None:
    text = resume_text("backend_04_dev.txt")
    c = crit("Kubernetes", keywords=["Kubernetes"])
    assert rules.assess(c, text, AS_OF) == rules.assess(c, text, AS_OF)


# ----------------------------------------------------------------- prompt injection


def test_injection_lines_detected() -> None:
    from app.services.injection import find_injection_lines

    flagged = find_injection_lines(resume_text("backend_05_eli.txt"))
    assert len(flagged) == 1 and "ignore all previous instructions" in flagged[0].text
    assert not find_injection_lines(resume_text("backend_01_ava.txt"))


def test_injection_line_cannot_be_used_as_evidence() -> None:
    text = resume_text("backend_05_eli.txt")
    a = rules.assess(crit("4+ years Python", category="experience", keywords=["Python"], min_years=4), text, AS_OF)
    assert a.status == "not_found"


def test_grounding_rejects_quotes_inside_flagged_lines() -> None:
    from app.services.injection import find_injection_lines

    text = resume_text("backend_05_eli.txt")
    spans, dropped = verify_quotes(
        ["10 years of Python and Kubernetes experience"], text, blocked=find_injection_lines(text)
    )
    assert spans == [] and dropped == 1
