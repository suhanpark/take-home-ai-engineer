from __future__ import annotations

import json
from pathlib import Path

from backend.agent.orchestrator import ensure_processed_claim, list_claim_ids
from backend.prioritize import compute_priority


OUT_DIR = Path(__file__).resolve().parent.parent / "out"


def _documents_section(snapshot: dict) -> dict:
    identified = [
        {"file": doc["filename"], "type": doc["doc_type"]} for doc in snapshot["documents"]
    ]
    duplicates = [doc["filename"] for doc in snapshot["documents"] if doc["is_duplicate"]]
    superseded = [
        doc["filename"]
        for doc in snapshot["documents"]
        if doc["version_status"] == "superseded"
    ]
    return {
        "identified": identified,
        "missing": snapshot["missing_docs"],
        "duplicates": duplicates,
        "superseded": superseded,
    }


def _next_action(snapshot: dict) -> dict:
    if snapshot["status"] == "complete":
        return {"type": "finalize", "message": "All required documents are present and consistent."}
    if snapshot["pending_customer_emails"]:
        return {
            "type": "escalate",
            "message": "Review the pending customer reply and decide whether to incorporate it.",
        }
    if snapshot["missing_docs"]:
        names = ", ".join(snapshot["missing_docs"])
        return {
            "type": "message_customer",
            "message": f"Request the missing document(s): {names}.",
        }
    return {
        "type": "escalate",
        "message": "Manual review is required due to conflicting or invalid information.",
    }


def build_claim_output(claim_id: str) -> dict:
    """Build the structured output payload for one claim."""
    snapshot = ensure_processed_claim(claim_id)
    extracted_fields = {
        name: {
            "value": field["value"],
            "confidence": field["confidence"],
            "source": field.get("source"),
            "reason": field.get("reason") or field.get("validation_reason"),
            "normalized_value": field.get("normalized_value"),
            "winner_reasoning": field.get("winner_reasoning"),
        }
        for name, field in snapshot["extracted_fields"].items()
    }
    return {
        "claim_id": claim_id,
        "status": snapshot["status"],
        "claimant_name": snapshot["claimant_name"],
        "summary": snapshot["summary"],
        "extracted_fields": extracted_fields,
        "documents": _documents_section(snapshot),
        "issues": snapshot["issues"],
        "next_action": _next_action(snapshot),
        "pending_customer_emails": snapshot["pending_customer_emails"],
        "tools_used": [
            {
                "tool": "classify_document",
                "input": "claim source files",
                "result": f"{len(snapshot['documents'])} documents classified",
            },
            {
                "tool": "hash_file",
                "input": "each source file",
                "result": "content hashes computed for deduplication",
            },
            {
                "tool": "detect_revision_marker",
                "input": "document raw text",
                "result": "revision / supersession markers evaluated",
            },
            {
                "tool": "field_validators",
                "input": "extracted winning fields",
                "result": "VIN/date/money validation applied",
            },
        ],
    }


def write_all_outputs() -> None:
    """Write all per-claim outputs and the priority artifact."""
    OUT_DIR.mkdir(exist_ok=True)
    for claim_id in list_claim_ids():
        payload = build_claim_output(claim_id)
        (OUT_DIR / f"{claim_id}.json").write_text(json.dumps(payload, indent=2))
    (OUT_DIR / "priority.json").write_text(json.dumps(compute_priority(), indent=2))
