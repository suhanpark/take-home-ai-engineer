from __future__ import annotations

import asyncio
import json
import logging
from time import perf_counter
from uuid import uuid4

from backend.agent.chat_tools import (
    check_required_docs,
    get_chat_context,
    get_field_values,
    get_pending_customer_email,
    incorporate_customer_reply,
    list_claim_documents,
    persist_chat_message,
)
from backend.chat_llm import ChatModelError, generate_chat_response


log = logging.getLogger(__name__)

FIELD_QUERIES = {
    "vin": "vin",
    "loss date": "date_of_loss",
    "date of loss": "date_of_loss",
    "payout": "insurance_payout",
    "insurance payout": "insurance_payout",
    "loan balance": "outstanding_loan_balance",
    "outstanding balance": "outstanding_loan_balance",
    "outstanding loan balance": "outstanding_loan_balance",
}

DOCUMENT_HINTS = ("document", "documents", "file", "files", "attachment", "attachments")
EMAIL_HINTS = (
    "email",
    "reply",
    "respond",
    "response",
    "say",
    "draft",
    "send",
    "message",
)


def _preview_text(text: str, limit: int = 140) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3] + "..."


def _summarize_tool_result(tool_name: str, result: object) -> str:
    if tool_name == "get_chat_context" and isinstance(result, dict):
        return (
            f"status={result.get('status')} "
            f"issues={len(result.get('issues', []))} "
            f"recent_messages={len(result.get('recent_messages', []))}"
        )
    if tool_name == "list_claim_documents" and isinstance(result, list):
        return f"documents={len(result)}"
    if tool_name == "check_required_docs" and isinstance(result, dict):
        return f"missing={result.get('missing', [])}"
    if tool_name == "get_pending_customer_email":
        return "pending_email=true" if result else "pending_email=false"
    if tool_name == "get_field_values" and isinstance(result, list):
        winners = sum(1 for row in result if row.get("is_winner"))
        return f"candidates={len(result)} winners={winners}"
    if tool_name == "incorporate_customer_reply":
        return f"status={result}"
    if tool_name == "llm_chat_completion" and isinstance(result, dict):
        return f"model={result.get('model')} answer_chars={result.get('answer_chars')}"
    return _preview_text(json.dumps(result, default=str), limit=180)


def _collect_tool_results(claim_id: str, user_content: str) -> tuple[dict, list[dict]]:
    lowered = user_content.lower()
    claim_context = get_chat_context(claim_id)
    tool_calls: list[dict] = [{"tool": "get_chat_context", "result": claim_context}]

    if "incorporate" in lowered and ("email" in lowered or "reply" in lowered):
        result = incorporate_customer_reply(claim_id)
        tool_calls.append({"tool": "incorporate_customer_reply", "result": result["status"]})
        claim_context = get_chat_context(claim_id)
        tool_calls.append({"tool": "get_chat_context", "result": claim_context})

    if any(hint in lowered for hint in DOCUMENT_HINTS):
        docs = list_claim_documents(claim_id)
        tool_calls.append({"tool": "list_claim_documents", "result": docs})

    if "missing" in lowered or "need" in lowered:
        missing_docs = check_required_docs(claim_id)
        tool_calls.append({"tool": "check_required_docs", "result": missing_docs})

    if any(hint in lowered for hint in EMAIL_HINTS):
        pending_email = get_pending_customer_email(claim_id)
        tool_calls.append({"tool": "get_pending_customer_email", "result": pending_email})

    for phrase, field_name in FIELD_QUERIES.items():
        if phrase in lowered:
            values = get_field_values(claim_id, field_name)
            tool_calls.append({"tool": "get_field_values", "result": values, "field_name": field_name})

    deduped: list[dict] = []
    seen: set[tuple[str, str | None]] = set()
    for tool_call in tool_calls:
        key = (tool_call["tool"], tool_call.get("field_name"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(tool_call)
    return claim_context, deduped


async def chat_stream(claim_id: str, user_content: str, request_id: str | None = None):
    """Emit SSE-style events for model-backed chat."""
    request_id = request_id or uuid4().hex[:8]
    started = perf_counter()
    route = "model_chat"

    log.info(
        "chat stream started request_id=%s claim_id=%s content=%r",
        request_id,
        claim_id,
        _preview_text(user_content),
    )

    try:
        claim_context, tool_calls = _collect_tool_results(claim_id, user_content)
        history = claim_context.get("recent_messages", [])

        for tool_call in tool_calls:
            yield {
                "event": "tool_call",
                "data": {
                    "name": tool_call["tool"],
                    "phase": "end",
                    "result": tool_call["result"],
                },
            }

        log.info(
            "chat context resolved request_id=%s claim_id=%s tool_calls=%s",
            request_id,
            claim_id,
            [
                {
                    "tool": tool_call["tool"],
                    "summary": _summarize_tool_result(tool_call["tool"], tool_call["result"]),
                }
                for tool_call in tool_calls
            ],
        )

        persist_chat_message(claim_id, "user", user_content, [])

        yield {
            "event": "tool_call",
            "data": {
                "name": "llm_chat_completion",
                "phase": "start",
                "result": {"request_id": request_id},
            },
        }

        completion = generate_chat_response(
            claim_id=claim_id,
            user_content=user_content,
            claim_context={k: v for k, v in claim_context.items() if k != "recent_messages"},
            tool_results=[
                {
                    "tool": tool_call["tool"],
                    "field_name": tool_call.get("field_name"),
                    "result": tool_call["result"],
                }
                for tool_call in tool_calls
            ],
            history=history,
            request_id=request_id,
        )

        llm_tool_call = {
            "tool": "llm_chat_completion",
            "result": {
                "model": completion.model,
                "answer_chars": len(completion.content),
            },
        }
        tool_calls.append(llm_tool_call)
        yield {
            "event": "tool_call",
            "data": {
                "name": "llm_chat_completion",
                "phase": "end",
                "result": llm_tool_call["result"],
            },
        }

        built = ""
        token_count = 0
        for token in completion.content.split():
            built = f"{built} {token}".strip()
            token_count += 1
            yield {"event": "token", "data": token + " "}
            await asyncio.sleep(0)
        persist_chat_message(claim_id, "assistant", built, tool_calls)

        elapsed_ms = round((perf_counter() - started) * 1000, 1)
        log.info(
            "chat stream completed request_id=%s claim_id=%s route=%s model=%s token_count=%s answer_chars=%s elapsed_ms=%s",
            request_id,
            claim_id,
            route,
            completion.model,
            token_count,
            len(built),
            elapsed_ms,
        )
        yield {"event": "done", "data": {"tool_calls": tool_calls}}
    except ChatModelError as exc:
        elapsed_ms = round((perf_counter() - started) * 1000, 1)
        log.warning(
            "chat stream model error request_id=%s claim_id=%s elapsed_ms=%s error=%s",
            request_id,
            claim_id,
            elapsed_ms,
            exc,
        )
        yield {"event": "error", "data": str(exc)}
        yield {"event": "done", "data": {"tool_calls": []}}
    except Exception:
        elapsed_ms = round((perf_counter() - started) * 1000, 1)
        log.exception(
            "chat stream failed request_id=%s claim_id=%s route=%s elapsed_ms=%s",
            request_id,
            claim_id,
            route,
            elapsed_ms,
        )
        raise


def encode_sse(event: dict) -> str:
    """Encode an event dict into SSE text format."""
    return f"event: {event['event']}\ndata: {json.dumps(event['data'])}\n\n"
