"""Draft hashing: approvals are bound to exact content (recipient + subject + body)."""

from __future__ import annotations

import hashlib


def content_hash(to_address: str | None, subject: str, body: str) -> str:
    payload = "\x1f".join([(to_address or "").strip().lower(), subject.strip(), body.strip()])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
