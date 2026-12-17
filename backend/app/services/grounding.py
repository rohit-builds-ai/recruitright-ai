"""Evidence grounding: every quote must exist verbatim in the stored resume text.

Matching ignores case, whitespace runs and typographic quote/dash variants so
that a model re-flowing a line break does not cause a false rejection, but any
change of words does. Unverifiable quotes are dropped and counted.
"""

from __future__ import annotations

import re

from app.domain import SourceSpan
from app.services.documents import Section, section_at
from app.services.injection import FlaggedSpan, overlaps

_TRANSLATE = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "•": "*"})
MIN_QUOTE_CHARS = 3


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    out: list[str] = []
    index: list[int] = []
    prev_space = False
    for i, ch in enumerate(text.translate(_TRANSLATE)):
        if ch.isspace():
            if prev_space:
                continue
            out.append(" ")
            index.append(i)
            prev_space = True
        else:
            out.append(ch.lower())
            index.append(i)
            prev_space = False
    return "".join(out), index


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_TRANSLATE)).strip().lower()


def locate(quote: str, text: str, sections: list[Section] | None = None) -> SourceSpan | None:
    """Return the span of `quote` in `text`, or None if it is not present."""
    q = _normalize(quote.strip().strip('"').strip())
    if len(q) < MIN_QUOTE_CHARS:
        return None
    norm, index = _normalize_with_map(text)
    pos = norm.find(q)
    if pos < 0:
        return None
    start = index[pos]
    end = index[pos + len(q) - 1] + 1
    return SourceSpan(
        quote=text[start:end],
        start=start,
        end=end,
        section=section_at(sections, start) if sections else None,
    )


def verify_quotes(
    quotes: list[str],
    text: str,
    sections: list[Section] | None = None,
    blocked: list[FlaggedSpan] | None = None,
) -> tuple[list[SourceSpan], int]:
    """Verify model-provided quotes. Returns (verified spans, number dropped)."""
    verified: list[SourceSpan] = []
    dropped = 0
    seen: set[tuple[int, int]] = set()
    for quote in quotes:
        span = locate(quote, text, sections)
        if span is None or (blocked and overlaps(blocked, span.start, span.end)):
            dropped += 1
            continue
        if (span.start, span.end) in seen:
            continue
        seen.add((span.start, span.end))
        verified.append(span)
    return verified, dropped


def line_span(text: str, start: int, end: int, sections: list[Section] | None = None) -> SourceSpan:
    """Expand [start, end) to the full containing line(s), trimmed."""
    ls = text.rfind("\n", 0, start) + 1
    le = text.find("\n", end)
    le = len(text) if le < 0 else le
    raw = text[ls:le]
    lead = len(raw) - len(raw.lstrip())
    s, e = ls + lead, ls + len(raw.rstrip())
    return SourceSpan(quote=text[s:e], start=s, end=e, section=section_at(sections, s) if sections else None)
