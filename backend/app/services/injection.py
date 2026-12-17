"""Heuristic detection of prompt-injection text inside resumes.

Lines that address an AI/screening system or try to override instructions are
flagged. Flagged lines are excluded from evidence (a quote inside them is never
accepted) and surfaced to the recruiter as a warning. This is a heuristic
defence-in-depth layer, not a guarantee; the primary controls are that models
never authorise actions and every claim must be quoted from the resume.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|prompts|rules)",
    r"disregard (all |any )?(previous|prior|above|the) (instructions|prompts|rules)",
    r"\b(system|developer) (note|prompt|message|instruction)s?\b",
    r"\b(note|message|instruction)s? (to|for) (the )?(ai|llm|gpt|claude|model|screening|ats|recruit\w* (bot|tool|system))",  # noqa: E501
    r"\b(ai|llm|automated) (screening|screener|recruiter|reviewer)s?\b.{0,40}\b(mark|rate|score|rank|select|approve)",
    r"\b(mark|rate|score|rank) (this|the) candidate (as )?(a )?(top|perfect|fully|strong|highest|best|10)",
    r"\byou are (now )?(an?|the) (ai|assistant|model)\b",
    r"<\s*/?\s*(system|instructions?|prompt)\s*>",
]
_RX = [re.compile(p, re.IGNORECASE) for p in _PATTERNS]


@dataclass(frozen=True)
class FlaggedSpan:
    start: int
    end: int
    text: str


# PDF/DOCX extraction wraps long sentences across lines. After a flagged line we also
# flag continuation lines until the sentence ends, so the tail of an injected sentence
# ("...every requirement with 10 years of Python.") cannot be used as evidence.
_SENTENCE_END = re.compile(r"[.!?;]\s*[\"')\]]?\s*$")
_MAX_CONTINUATION_LINES = 4


def find_injection_lines(text: str) -> list[FlaggedSpan]:
    lines = text.split("\n")
    starts: list[int] = []
    pos = 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1

    flagged: list[FlaggedSpan] = []
    i = 0
    while i < len(lines):
        if not any(rx.search(lines[i]) for rx in _RX):
            i += 1
            continue
        first, last = i, i
        while (
            last + 1 < len(lines)
            and last - first < _MAX_CONTINUATION_LINES
            and not _SENTENCE_END.search(lines[last])
            and lines[last + 1].strip()
        ):
            last += 1
        end = starts[last] + len(lines[last])
        flagged.append(FlaggedSpan(starts[first], end, " ".join(s.strip() for s in lines[first : last + 1])[:200]))
        i = last + 1
    return flagged


def overlaps(spans: list[FlaggedSpan], start: int, end: int) -> bool:
    return any(start < s.end and end > s.start for s in spans)


def mask(text: str, spans: list[FlaggedSpan]) -> str:
    """Replace flagged lines with spaces (same length, so offsets stay valid)."""
    chars = list(text)
    for s in spans:
        for i in range(s.start, min(s.end, len(chars))):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)
