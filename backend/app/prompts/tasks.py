"""Versioned task prompts. Change PROMPT_VERSION whenever wording changes."""

from __future__ import annotations

from pathlib import Path

PROMPT_VERSION = "2026-12-17.1"
SYSTEM_PROMPT = (Path(__file__).parent / "system.md").read_text(encoding="utf-8")

EXTRACT_CRITERIA = """Extract the hiring criteria from the job description below.

For each distinct requirement produce one criterion:
- text: the requirement, close to the original wording
- kind: "must" for required items, "nice" for preferred / nice-to-have / bonus items
- category: skill | experience | education | certification | other
- keywords: 1-6 concrete, searchable technologies or terms (empty if none)
- match_mode: "any" if the requirement lists alternatives (X or Y), else "all"
- min_years: the minimum years if stated, otherwise null
- ambiguity_note: a short note if the wording is vague, or if it could act as a proxy for a protected
  characteristic (e.g. "digital native", "recent graduate", "native speaker", "culture fit"); otherwise null.
Do not turn vague wording into strict exclusion criteria. Skip responsibilities, perks and company description.

<job_description>
{job_description}
</job_description>"""

EXTRACT_PROFILE = """Extract a structured profile from the resume below.

For every item, include `quote`: a short verbatim excerpt (one line) from the resume that supports it.
Only include information explicitly present. Leave fields null or lists empty when not stated.
Do not extract age, date of birth, gender, nationality, photo descriptions, marital status or similar.
Add a warning for anything missing or ambiguous (for example "no dates for most recent role").
Today's date for computing durations of current roles: {as_of}.

<resume>
{resume}
</resume>"""

ASSESS = """Assess the resume against ONE hiring criterion.

Criterion: {criterion}
Kind: {kind}. Category: {category}. Keywords: {keywords}. Match mode: {match_mode}. Minimum years: {min_years}.
Today's date for computing durations of current roles: {as_of}.

Choose status:
- "supported": the resume explicitly shows the criterion is met
- "partial": some but not all of it is shown (e.g. fewer years, only listed without use, only some keywords)
- "contradicted": the resume explicitly says something incompatible (e.g. "no experience with X")
- "not_found": the resume does not mention it (this is NOT evidence that the candidate lacks it)
Give 1-3 verbatim quotes from the resume as evidence (none for not_found), confidence (high/medium/low),
and a one-to-three sentence explanation that refers only to the quotes.

<resume>
{resume}
</resume>"""

QUESTIONS = """Write interview questions for a {role_title} interview.

Criteria and verified evidence (index: kind | criterion | status | explanation | quotes):
{assessed}

Write 6-10 questions:
- For supported criteria: probe depth on the specific quoted experience (kind "technical" or "project").
- For partial / not_found / contradicted must-have criteria: give the candidate a fair chance to describe
  relevant experience the resume may not show (kind "gap"). Never assume they lack it.
- Add exactly 2 behavioral questions relevant to the role (kind "behavioral").
Set criterion_ref to the criterion index the question probes (null for behavioral).
Never ask about personal characteristics, family, health, age, origin, or anything unrelated to the job."""

EMAIL = """Draft a short, friendly follow-up email inviting the candidate to an interview for the
{role_title} position. Candidate first name: {first_name}.
If useful, mention up to three topics we would like to hear more about: {topics}.
The email must not reject the candidate, mention scores, or reference personal characteristics.
End with "Best regards," and "[Your name]". It will be reviewed and approved by a recruiter before sending."""
