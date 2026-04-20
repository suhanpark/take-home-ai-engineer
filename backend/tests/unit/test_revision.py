from __future__ import annotations

from backend.tools.revision import detect_revision_marker


def test_detect_revision_marker_positive() -> None:
    result = detect_revision_marker("REVISED settlement breakdown that supersedes prior version")

    assert result["is_revised"] is True
    assert result["stamp_text"] == "REVISED"


def test_detect_revision_marker_negative() -> None:
    result = detect_revision_marker("Final insurance settlement breakdown")

    assert result["is_revised"] is False
    assert result["stamp_text"] is None

