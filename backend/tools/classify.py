from __future__ import annotations

from pathlib import Path


def classify_document(path: str | Path, raw_text: str = "") -> str:
    """Classify a document using filename heuristics, then light text hints."""
    filename = Path(path).name.lower()
    if "police" in filename:
        return "police_report"
    if "finance" in filename:
        return "finance_agreement"
    if "settlement" in filename:
        return "settlement_breakdown"
    if "reply" in filename:
        return "customer_reply"
    if "tow" in filename:
        return "tow_receipt"
    if "adjuster" in filename:
        return "adjuster_note"

    lowered = raw_text.lower()
    if "police department" in lowered or "incident report" in lowered:
        return "police_report"
    if "settlement breakdown" in lowered or "insurance payout" in lowered:
        return "settlement_breakdown"
    if "loan details" in lowered or "monthly payment" in lowered:
        return "finance_agreement"
    return "unknown"

