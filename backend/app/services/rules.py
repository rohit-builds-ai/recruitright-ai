"""Deterministic, explainable extraction and evidence rules.

Used by the demo provider (no network, no API key). Every decision here is a
readable rule so that the demo output can be explained line by line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.domain import (
    CandidateProfile,
    CriteriaExtraction,
    CriterionAssessment,
    CriterionDraft,
    EducationItem,
    ExperienceItem,
    QuoteClaim,
    SimpleItem,
    SkillItem,
    SourceSpan,
)
from app.services.documents import Section, section_at, split_sections
from app.services.grounding import line_span
from app.services.injection import find_injection_lines, mask
from app.services.taxonomy import aliases_for, canonicalize, find_skills

# ----------------------------------------------------------------- job description

_MUST_HEAD = re.compile(
    r"^(requirements?|what you('|’)?ll need|what we('|’)?re looking for|must[- ]haves?|"
    r"(minimum |basic |required )?qualifications|you have|required( skills)?|key skills)\s*:?$",
    re.I,
)
_NICE_HEAD = re.compile(
    r"^(nice[- ]to[- ]haves?|preferred( qualifications)?|bonus( points)?|pluses|desirable|"
    r"good to have|additional qualifications)\s*:?$",
    re.I,
)
_OTHER_HEAD = re.compile(
    r"^(responsibilities|what you('|’)?ll do|about (the role|us)|benefits|perks|the role|"
    r"about you|how to apply|our stack)\s*:?$",
    re.I,
)
_BULLET = re.compile(r"^\s*(?:[-*•·▪◦]|\d+[.)])\s+")
_YEARS = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)\b", re.I)
_DEGREE_WORDS = re.compile(
    r"\b(bachelor'?s?|master'?s?|ph\.?d|degree|b\.?s\.?c?|m\.?s\.?c?|b\.?a\.?|b\.?tech|m\.?tech|diploma)\b",
    re.I,
)
_CERT_WORDS = re.compile(r"\bcertif(ied|ication|icate)s?\b", re.I)
_NICE_INLINE = re.compile(r"\b(nice to have|is a plus|a plus|preferred|bonus|desirable)\b", re.I)
_VAGUE = re.compile(
    r"\b(strong|excellent|solid|good|great|familiarity|exposure|passion(ate)?|ninja|rockstar|"
    r"self[- ]starter|fast[- ]paced)\b",
    re.I,
)
_PROXY_RISK = re.compile(
    r"\b(young|youthful|digital native|recent graduates? only|native (english )?speaker|"
    r"under \d{2}|age \d{2}|culture fit|male|female|married|single)\b",
    re.I,
)
_PHRASE_AFTER = re.compile(
    r"\b(?:experience|knowledge|familiarity|background|expertise|proficiency)\s+(?:with|in|of|building)\s+"
    r"([a-z0-9 ./+#-]{3,60})",
    re.I,
)
_STOP = {"and", "or", "the", "a", "an", "of", "with", "in", "for", "to", "on", "using", "at", "such", "as"}


def extract_criteria(jd: str) -> CriteriaExtraction:
    mode: str | None = None  # "must" | "nice" | None (skip)
    saw_heading = False
    drafts: list[CriterionDraft] = []
    for raw in jd.split("\n"):
        line = raw.strip()
        if not line:
            continue
        bare = _BULLET.sub("", line).strip().rstrip(":").strip()
        if len(line) <= 60 and not _BULLET.match(line):
            if _MUST_HEAD.match(bare):
                mode, saw_heading = "must", True
                continue
            if _NICE_HEAD.match(bare):
                mode, saw_heading = "nice", True
                continue
            if _OTHER_HEAD.match(bare):
                mode, saw_heading = None, True
                continue
        if not _BULLET.match(line):
            continue
        if saw_heading and mode is None:
            continue
        kind = mode or "must"
        if _NICE_INLINE.search(bare):
            kind = "nice"
        drafts.append(_criterion_from_text(bare, kind))
    return CriteriaExtraction(criteria=drafts[:30])


def _criterion_from_text(text: str, kind: str) -> CriterionDraft:
    skills = [c for c, _, _ in find_skills(text)]
    keywords = list(dict.fromkeys(skills))
    years_m = _YEARS.search(text)
    min_years = float(years_m.group(1)) if years_m else None
    if _DEGREE_WORDS.search(text):
        category = "education"
        keywords = keywords or _education_fields(text)
    elif _CERT_WORDS.search(text):
        category = "certification"
    elif min_years is not None:
        category = "experience"
    elif keywords:
        category = "skill"
    else:
        category = "other"
    if not keywords and category not in ("education",):
        m = _PHRASE_AFTER.search(text)
        if m:
            phrase = re.split(r"[,.;(]", m.group(1))[0]
            words = [w for w in phrase.lower().split() if w not in _STOP][:4]
            if words:
                keywords = [" ".join(words)]
    lowered = f" {text.lower()} "
    match_mode = "any" if (" or " in lowered or " one of " in lowered or "/" in text) else "all"
    notes: list[str] = []
    if _PROXY_RISK.search(text):
        notes.append("Possible protected-characteristic proxy; review or remove this criterion.")
    if _VAGUE.search(text):
        notes.append("Vague wording; decide what evidence should count.")
    if not keywords and min_years is None:
        notes.append("No concrete terms found; this criterion needs manual review.")
    return CriterionDraft(
        text=text[:500],
        kind="nice" if kind == "nice" else "must",
        category=category,  # type: ignore[arg-type]
        keywords=keywords[:12],
        match_mode=match_mode,  # type: ignore[arg-type]
        min_years=min_years,
        ambiguity_note=" ".join(notes) or None,
    )


def _education_fields(text: str) -> list[str]:
    m = re.search(r"\b(?:in|of)\s+([A-Z][A-Za-z ]{2,40}?)(?:\s*(?:,|or|and|\.|\(|$))", text)
    return [m.group(1).strip()] if m else []


# ----------------------------------------------------------------- resume profile

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DATE = rf"(?:{_MONTH}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}})"
_RANGE = re.compile(rf"(?P<start>{_DATE})\s*(?:-|–|—|to)\s*(?P<end>{_DATE}|present|current|now|today)", re.I)
_MONTHS = {
    m: i
    for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)
}


def _parse_date(token: str, as_of: date, *, is_end: bool) -> date | None:
    t = token.strip().lower().rstrip(".")
    if t in {"present", "current", "now", "today"}:
        return as_of
    m = re.match(r"(\d{1,2})/(\d{4})", t)
    if m:
        return date(int(m.group(2)), max(1, min(12, int(m.group(1)))), 1)
    m = re.match(r"([a-z]+)\.?\s+(\d{4})", t)
    if m:
        month = _MONTHS.get(m.group(1)[:3])
        if month:
            return date(int(m.group(2)), month, 1)
    m = re.match(r"(\d{4})$", t)
    if m:
        return date(int(m.group(1)), 12 if is_end else 1, 1)
    return None


@dataclass
class ExperienceBlock:
    item: ExperienceItem
    start: int
    end: int
    begin: date | None
    finish: date | None


def experience_blocks(text: str, sections: list[Section], as_of: date) -> list[ExperienceBlock]:
    exp_sections = [s for s in sections if s.name == "experience"]
    if not exp_sections:
        return []
    blocks: list[ExperienceBlock] = []
    for sec in exp_sections:
        body = text[sec.start : sec.end]
        matches = list(_RANGE.finditer(body))
        starts: list[int] = []
        for m in matches:
            abs_start = sec.start + m.start()
            line_start = text.rfind("\n", 0, abs_start) + 1
            line_prefix = text[line_start:abs_start].strip(" |,-–—")
            if line_prefix:  # heading on the same line as the dates
                starts.append(line_start)
            else:  # heading on the line above the dates
                prev = text.rfind("\n", 0, max(0, line_start - 1)) + 1
                starts.append(prev if prev > sec.start else line_start)
        heading_line_end = text.find("\n", sec.start)
        for i, m in enumerate(matches):
            abs_start = sec.start + m.start()
            block_start = max(starts[i], heading_line_end + 1 if heading_line_end >= 0 else sec.start)
            block_end = starts[i + 1] if i + 1 < len(matches) else sec.end
            block_end = max(block_end, abs_start + 1)
            begin = _parse_date(m.group("start"), as_of, is_end=False)
            finish = _parse_date(m.group("end"), as_of, is_end=True)
            years = None
            if begin and finish and finish >= begin:
                years = round(((finish.year - begin.year) * 12 + finish.month - begin.month) / 12, 1)
            heading = line_span(text, block_start, block_start + 1, sections)
            title, org = _title_org(heading.quote, m.group(0))
            blocks.append(
                ExperienceBlock(
                    item=ExperienceItem(
                        title=title,
                        organization=org,
                        start=m.group("start"),
                        end=m.group("end"),
                        years=years,
                        source=line_span(text, abs_start, abs_start + len(m.group(0)), sections)
                        if title is None
                        else heading,
                    ),
                    start=block_start,
                    end=block_end,
                    begin=begin,
                    finish=finish,
                )
            )
    return blocks


def _title_org(heading: str, date_text: str) -> tuple[str | None, str | None]:
    h = heading.replace(date_text, "").strip(" |,-–—")
    if not h or _RANGE.search(h):
        return None, None
    parts = [p.strip() for p in re.split(r"\s+(?:at|@)\s+|\s*[|,–—]\s*|\s+-\s+", h) if p.strip()]
    if not parts:
        return None, None
    return parts[0][:120], (parts[1][:120] if len(parts) > 1 else None)


def merged_years(blocks: list[ExperienceBlock]) -> float:
    spans = sorted((b.begin, b.finish) for b in blocks if b.begin and b.finish and b.finish >= b.begin)
    total_months = 0
    cur_s: date | None = None
    cur_e: date | None = None
    for s, e in spans:
        if cur_s is None or cur_e is None:
            cur_s, cur_e = s, e
        elif s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total_months += (cur_e.year - cur_s.year) * 12 + cur_e.month - cur_s.month
            cur_s, cur_e = s, e
    if cur_s and cur_e:
        total_months += (cur_e.year - cur_s.year) * 12 + cur_e.month - cur_s.month
    return round(total_months / 12, 1)


def extract_profile(text: str, as_of: date) -> CandidateProfile:
    text = mask(text, find_injection_lines(text))
    sections = split_sections(text)
    names = {s.name for s in sections}
    warnings: list[str] = []

    display_name = None
    for line in text.split("\n")[:3]:
        cand = line.strip()
        if 2 <= len(cand.split()) <= 4 and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", cand) and not _section_word(cand):
            display_name = cand
            break
    email_m = _EMAIL.search(text)

    skills: dict[str, SkillItem] = {}
    for canonical, s, e in find_skills(text):
        sec_name = section_at(sections, s)
        existing = skills.get(canonical)
        if existing is None or (existing.source and existing.source.section != "skills" and sec_name == "skills"):
            span = SourceSpan(quote=text[s:e], start=s, end=e, section=sec_name)
            skills[canonical] = SkillItem(name=canonical, source=span)

    blocks = experience_blocks(text, sections, as_of)
    if "experience" not in names:
        warnings.append("No experience section was detected; work history may be missing or unlabelled.")
    elif not blocks:
        warnings.append("Experience section found but no date ranges could be read.")

    education: list[EducationItem] = []
    for sec in (s for s in sections if s.name == "education"):
        for span in _lines(text, sec, sections):
            if _DEGREE_WORDS.search(span.quote):
                degree, field = _degree_field(span.quote)
                education.append(EducationItem(degree=degree, field=field, source=span))
    if "education" not in names:
        warnings.append("No education section was detected.")

    projects = [
        SimpleItem(text=s.quote[:200], source=s)
        for sec in sections
        if sec.name == "projects"
        for s in _lines(text, sec, sections)
    ][:8]
    certs = [
        SimpleItem(text=s.quote[:200], source=s)
        for sec in sections
        if sec.name == "certifications"
        for s in _lines(text, sec, sections)
    ][:8]
    summary_sec = next((s for s in sections if s.name == "summary"), None)
    summary = None
    if summary_sec:
        lines = _lines(text, summary_sec, sections)
        summary = " ".join(s.quote for s in lines)[:400] or None
    if not email_m:
        warnings.append("No email address found.")

    return CandidateProfile(
        display_name=display_name,
        email=email_m.group(0) if email_m else None,
        summary=summary,
        skills=list(skills.values()),
        experience=[b.item for b in blocks],
        education=education,
        projects=projects,
        certifications=certs,
        total_years_experience=merged_years(blocks) if blocks else None,
        warnings=warnings,
    )


def _section_word(s: str) -> bool:
    return s.strip().lower() in {"curriculum vitae", "resume", "résumé", "cv"}


def _lines(text: str, sec: Section, sections: list[Section]) -> list[SourceSpan]:
    out: list[SourceSpan] = []
    pos = sec.start
    first = True
    for line in text[sec.start : sec.end].split("\n"):
        if first:  # skip heading line
            first = False
            pos += len(line) + 1
            continue
        if line.strip():
            out.append(line_span(text, pos, pos + max(1, len(line)), sections))
        pos += len(line) + 1
    return out


def _degree_field(line: str) -> tuple[str | None, str | None]:
    m = _DEGREE_WORDS.search(line)
    degree = m.group(0) if m else None
    fm = re.search(r"\b(?:in|of)\s+([A-Z][A-Za-z &]{2,50})", line)
    field = fm.group(1).strip() if fm else None
    return degree, field


# ----------------------------------------------------------------- evidence

_NEGATION = (
    r"(?:no|without|lack(?:ing)?|zero)\s+(?:professional\s+|prior\s+|hands[- ]on\s+|commercial\s+)?"
    r"(?:experience|exposure|background)\s+(?:with|in|using)\s+(?:\w+\s+){0,3}?"
)
_NEGATION2 = (
    r"(?:not\s+(?:yet\s+)?(?:familiar|experienced|worked)\s+with|never\s+(?:used|worked\s+with))\s+(?:\w+\s+){0,3}?"
)
_WEAK = (
    r"(?:currently\s+learning|learning|beginner(?:-level)?\s+(?:in|with)?|basic\s+(?:knowledge|understanding)\s+of|"
    r"introductory|coursework\s+(?:in|on))\s+(?:\w+\s+){0,2}?"
)


@dataclass
class Hit:
    keyword: str
    span: SourceSpan
    section: str | None


def keyword_hits(keyword: str, text: str, sections: list[Section]) -> list[Hit]:
    hits: list[Hit] = []
    canonical = canonicalize(keyword)
    if canonical:
        for c, s, _e in find_skills(text):
            if c == canonical:
                hits.append(Hit(keyword, line_span(text, s, s + 1, sections), section_at(sections, s)))
        return _dedupe(hits)
    # Free-text phrase: every significant word must appear (prefix match) in one line.
    words = [w for w in re.findall(r"[a-z0-9+#.]+", keyword.lower()) if w not in _STOP]
    if not words:
        return []
    pos = 0
    for line in text.split("\n"):
        low = line.lower()
        if line.strip() and all(w[:5] in low for w in words):
            hits.append(
                Hit(keyword, line_span(text, pos, pos + max(1, len(line)), sections), section_at(sections, pos))
            )
        pos += len(line) + 1
    return _dedupe(hits)


def _dedupe(hits: list[Hit]) -> list[Hit]:
    seen: set[int] = set()
    out = []
    for h in hits:
        if h.span.start in seen:
            continue
        seen.add(h.span.start)
        out.append(h)
    return out


def _negated(keyword: str, text: str, pattern: str) -> SourceSpan | None:
    for alias in aliases_for(keyword):
        m = re.search(pattern + re.escape(alias) + r"\b", text, re.I)
        if m:
            return line_span(text, m.start(), m.end())
    return None


WORK_SECTIONS = {"experience", "projects", "summary"}


def assess(criterion: CriterionDraft, text: str, as_of: date) -> CriterionAssessment:
    text = mask(text, find_injection_lines(text))
    sections = split_sections(text)
    keywords = criterion.keywords

    if criterion.category == "education":
        return _assess_education(criterion, text, sections)

    if not keywords and criterion.min_years is None:
        return CriterionAssessment(
            status="not_found",
            confidence="low",
            explanation="This criterion has no concrete, searchable terms, so the demo engine "
            "cannot look for evidence. Add keywords or review the resume manually.",
            evidence=[],
        )

    for kw in keywords:
        neg = _negated(kw, text, _NEGATION) or _negated(kw, text, _NEGATION2)
        if neg:
            return CriterionAssessment(
                status="contradicted",
                confidence="high",
                explanation=f"The resume explicitly states a lack of experience with {kw}.",
                evidence=[QuoteClaim(quote=neg.quote)],
            )

    per_kw = {kw: keyword_hits(kw, text, sections) for kw in keywords}
    found = [kw for kw, h in per_kw.items() if h]
    missing = [kw for kw, h in per_kw.items() if not h]
    work_found = [kw for kw, h in per_kw.items() if any(x.section in WORK_SECTIONS for x in h)]

    evidence_hits: list[Hit] = []
    for kw in keywords:
        hits = sorted(per_kw[kw], key=lambda h: (h.section not in WORK_SECTIONS, h.span.start))
        evidence_hits.extend(hits[:2])
    quotes = [QuoteClaim(quote=h.span.quote) for h in evidence_hits[:4]]

    weak = next((w for kw in found if (w := _negated(kw, text, _WEAK))), None)

    if criterion.min_years is not None:
        return _assess_years(criterion, text, sections, as_of, per_kw, quotes, found, missing)

    any_mode = criterion.match_mode == "any"
    satisfied = bool(found) if any_mode else not missing
    if not found:
        return CriterionAssessment(
            status="not_found",
            confidence="medium",
            explanation=f"No mention of {', '.join(keywords)} was found in the resume. "
            "Absence in the resume is not evidence that the candidate lacks the skill.",
            evidence=[],
        )
    if weak is not None:
        return CriterionAssessment(
            status="partial",
            confidence="medium",
            explanation="The resume describes only beginner-level or in-progress learning for this area.",
            evidence=[QuoteClaim(quote=weak.quote)] + quotes[:2],
        )
    if satisfied:
        in_work = bool(work_found) if any_mode else set(work_found) >= set(found)
        if in_work:
            return CriterionAssessment(
                status="supported",
                confidence="high",
                explanation=f"{', '.join(found)} appears in work or project descriptions.",
                evidence=quotes,
            )
        listed_only = [k for k in found if k not in work_found]
        used = [k for k in found if k in work_found]
        explanation = (
            f"{', '.join(listed_only)} {'is' if len(listed_only) == 1 else 'are'} listed in the skills "
            "section, but no work or project description shows "
            f"{'it' if len(listed_only) == 1 else 'them'} being used."
        )
        if used:
            explanation = f"{', '.join(used)} appears in work or project descriptions. " + explanation
        return CriterionAssessment(status="partial", confidence="medium", explanation=explanation, evidence=quotes)
    return CriterionAssessment(
        status="partial",
        confidence="medium",
        explanation=f"Found {', '.join(found)}; no mention of {', '.join(missing)}.",
        evidence=quotes,
    )


def _assess_years(
    criterion: CriterionDraft,
    text: str,
    sections: list[Section],
    as_of: date,
    per_kw: dict[str, list[Hit]],
    quotes: list[QuoteClaim],
    found: list[str],
    missing: list[str],
) -> CriterionAssessment:
    required = criterion.min_years or 0
    blocks = experience_blocks(text, sections, as_of)
    if criterion.keywords:

        def relevant(b: ExperienceBlock) -> bool:
            block_text = text[b.start : b.end]
            return any(keyword_hits(kw, block_text, split_sections(block_text)) for kw in criterion.keywords)

        rel = [b for b in blocks if relevant(b)]
    else:
        rel = blocks
    years = merged_years(rel)
    block_quotes = [QuoteClaim(quote=b.item.source.quote) for b in rel if b.item.source][:3]
    label = ", ".join(criterion.keywords) if criterion.keywords else "professional work"
    if rel and years >= required:
        return CriterionAssessment(
            status="supported",
            confidence="high" if years >= required + 0.5 else "medium",
            explanation=f"About {years:g} years of {label} experience across {len(rel)} role(s) "
            f"(requirement: {required:g}+). Calculated from the date ranges in the resume.",
            evidence=(block_quotes + quotes)[:4],
        )
    if rel:
        return CriterionAssessment(
            status="partial",
            confidence="medium",
            explanation=f"About {years:g} years of {label} experience found in dated roles; the "
            f"requirement is {required:g}+ years. Overlapping roles are counted once.",
            evidence=(block_quotes + quotes)[:4],
        )
    if found:
        return CriterionAssessment(
            status="partial",
            confidence="low",
            explanation=f"{', '.join(found)} is mentioned, but the duration of that experience "
            "could not be determined from dated roles.",
            evidence=quotes,
        )
    return CriterionAssessment(
        status="not_found",
        confidence="medium" if blocks else "low",
        explanation=f"No dated experience involving {label} was found."
        + ("" if blocks else " No readable date ranges exist in the resume."),
        evidence=[],
    )


def _assess_education(criterion: CriterionDraft, text: str, sections: list[Section]) -> CriterionAssessment:
    edu_secs = [s for s in sections if s.name == "education"]
    lines = [s for sec in edu_secs for s in _lines(text, sec, sections) if _DEGREE_WORDS.search(s.quote)]
    equivalent = "equivalent" in criterion.text.lower()
    if not lines:
        return CriterionAssessment(
            status="not_found",
            confidence="medium",
            explanation="No degree was found in an education section."
            + (" The criterion accepts equivalent experience; review work history." if equivalent else ""),
            evidence=[],
        )
    fields = [k.lower() for k in criterion.keywords]
    matching = [s for s in lines if not fields or any(f[:6] in s.quote.lower() for f in fields)]
    if matching:
        return CriterionAssessment(
            status="supported",
            confidence="high",
            explanation="A matching degree is listed in the education section.",
            evidence=[QuoteClaim(quote=s.quote) for s in matching[:2]],
        )
    return CriterionAssessment(
        status="partial",
        confidence="medium",
        explanation="A degree is listed, but in a different field from the one requested."
        + (" The criterion accepts equivalent experience." if equivalent else ""),
        evidence=[QuoteClaim(quote=s.quote) for s in lines[:2]],
    )


# ----------------------------------------------------------------- keyword baseline


def keyword_baseline(criterion: CriterionDraft, text: str) -> str:
    """The transparent baseline used in evaluation: any keyword anywhere = supported."""
    low = text.lower()
    terms = criterion.keywords or [w for w in re.findall(r"[a-z]{4,}", criterion.text.lower())][:3]
    hits = [t for t in terms if any(a in low for a in aliases_for(t))]
    if not terms:
        return "not_found"
    return "supported" if hits else "not_found"
