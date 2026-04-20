from __future__ import annotations

import json
import logging

from sqlmodel import Session, select

from backend.agent.reply import incorporate_reply
from backend.agent.orchestrator import get_claim_snapshot
from backend.db import ChatMessage, Document, ExtractedField, FieldName, REQUIRED_DOC_TYPES, engine
from backend.output import build_claim_output

log = logging.getLogger(__name__)


def list_claim_documents(claim_id: str) -> list[dict]:
    """Return the documents persisted for a claim."""
    with Session(engine) as session:
        rows = session.exec(select(Document).where(Document.claim_id == claim_id)).all()
        documents = [
            {
                "filename": row.filename,
                "doc_type": row.doc_type.value,
                "version_status": row.version_status.value,
            }
            for row in rows
        ]
    log.info("list_claim_documents claim_id=%s count=%s", claim_id, len(documents))
    return documents


def get_field_values(claim_id: str, field_name: str) -> list[dict]:
    """Return all observed values for a field."""
    with Session(engine) as session:
        rows = session.exec(
            select(ExtractedField).where(
                ExtractedField.claim_id == claim_id,
                ExtractedField.name == FieldName(field_name),
            )
        ).all()
        values = [
            {
                "value": row.value,
                "normalized_value": row.normalized_value,
                "validation_ok": row.validation_ok,
                "is_winner": row.is_winner,
                "winner_reasoning": row.winner_reasoning,
            }
            for row in rows
        ]
    winners = sum(1 for row in values if row["is_winner"])
    log.info(
        "get_field_values claim_id=%s field_name=%s candidates=%s winners=%s",
        claim_id,
        field_name,
        len(values),
        winners,
    )
    return values


def reconcile_field(claim_id: str, field_name: str) -> dict:
    """Return the winner and competing values for a field."""
    values = get_field_values(claim_id, field_name)
    winner = next((value for value in values if value["is_winner"]), None)
    return {"winner": winner, "candidates": values}


def check_required_docs(claim_id: str) -> dict:
    """Return missing required document types."""
    with Session(engine) as session:
        docs = session.exec(select(Document).where(Document.claim_id == claim_id)).all()
        present = {doc.doc_type.value for doc in docs}
    result = {"missing": sorted(REQUIRED_DOC_TYPES.difference(present))}
    log.info("check_required_docs claim_id=%s missing=%s", claim_id, result["missing"])
    return result


def get_pending_customer_email(claim_id: str) -> dict | None:
    """Return the first unprocessed email for a claim."""
    payload = build_claim_output(claim_id)
    emails = payload.get("pending_customer_emails", [])
    result = emails[0] if emails else None
    log.info("get_pending_customer_email claim_id=%s found=%s", claim_id, result is not None)
    return result


def get_chat_context(claim_id: str) -> dict:
    """Return authoritative claim context for model-backed chat."""
    payload = build_claim_output(claim_id)
    snapshot = get_claim_snapshot(claim_id)
    context = {
        "claim_id": payload["claim_id"],
        "claimant_name": payload.get("claimant_name"),
        "status": payload.get("status"),
        "summary": payload.get("summary"),
        "extracted_fields": payload.get("extracted_fields", {}),
        "documents": payload.get("documents", {}),
        "issues": payload.get("issues", []),
        "next_action": payload.get("next_action"),
        "pending_customer_emails": payload.get("pending_customer_emails", []),
        "available_files": snapshot.get("available_files", []),
        "recent_messages": snapshot.get("messages", [])[-8:],
    }
    log.info(
        "get_chat_context claim_id=%s status=%s issues=%s missing_docs=%s recent_messages=%s",
        claim_id,
        context["status"],
        len(context["issues"]),
        context["documents"].get("missing", []),
        len(context["recent_messages"]),
    )
    return context
def incorporate_customer_reply(claim_id: str) -> dict:
    """Incorporate a pending reply and return fresh claim output."""
    result = incorporate_reply(claim_id)
    log.info("incorporate_customer_reply claim_id=%s status=%s", claim_id, result.get("status"))
    return result


def persist_chat_message(claim_id: str, role: str, content: str, tool_calls: list[dict]) -> None:
    """Persist a chat transcript message."""
    with Session(engine) as session:
        session.add(
            ChatMessage(
                claim_id=claim_id,
                role=role,
                content=content,
                tool_calls_json=json.dumps(tool_calls),
            )
        )
        session.commit()
    log.info(
        "persist_chat_message claim_id=%s role=%s content_chars=%s tool_calls=%s",
        claim_id,
        role,
        len(content),
        [tool_call.get("tool") for tool_call in tool_calls],
    )
