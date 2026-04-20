from __future__ import annotations

from backend.agent.orchestrator import process_claim


def incorporate_reply(claim_id: str) -> dict:
    """Process a claim including any pending customer reply."""
    return process_claim(claim_id, incorporate_email=True)

