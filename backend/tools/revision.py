from __future__ import annotations

import re


REVISION_PATTERNS = [
    re.compile(r"\brevised\b", re.IGNORECASE),
    re.compile(r"\bsupersedes\b", re.IGNORECASE),
    re.compile(r"\bprocessed\b", re.IGNORECASE),
]


def detect_revision_marker(raw_text: str) -> dict[str, str | bool | None]:
    """Detect whether a document appears to be revised or superseded."""
    text = raw_text.strip()
    lowered = text.lower()

    supersedes_phrase = None
    for phrase in ("supersedes prior version", "supersedes", "revised version"):
        if phrase in lowered:
            supersedes_phrase = phrase
            break

    stamp_text = None
    for pattern in REVISION_PATTERNS:
        match = pattern.search(text)
        if match:
            stamp_text = match.group(0)
            break

    return {
        "is_revised": bool(stamp_text or supersedes_phrase),
        "supersedes_phrase": supersedes_phrase,
        "stamp_text": stamp_text,
    }

