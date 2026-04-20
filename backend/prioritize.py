from __future__ import annotations

from backend.agent.orchestrator import ensure_processed_claim, list_claim_ids


STATUS_BASE = {
    "complete": 100,
    "incomplete": 60,
    "needs_review": 40,
    "processing": 0,
}


def compute_priority() -> dict:
    """Compute a deterministic cross-claim processing order."""
    ranked: list[dict] = []
    for claim_id in list_claim_ids():
        snapshot = ensure_processed_claim(claim_id)
        score = STATUS_BASE[snapshot["status"]]
        score -= 10 * len(snapshot["missing_docs"])
        score -= 5 * len(snapshot["issues"])
        if snapshot["pending_customer_emails"]:
            score += 5
        reason = (
            "ready to finalize"
            if snapshot["status"] == "complete"
            else f"{snapshot['status']} with {len(snapshot['issues'])} issue(s)"
        )
        ranked.append({"claim_id": claim_id, "score": score, "reason": reason})

    ranked.sort(key=lambda item: item["score"], reverse=True)
    return {
        "processing_order": [
            {"claim_id": item["claim_id"], "reason": item["reason"]} for item in ranked
        ]
    }
