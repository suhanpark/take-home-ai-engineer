from __future__ import annotations

import asyncio

from backend import streaming
from backend.chat_llm import ChatCompletionResult, ChatModelError


def test_chat_stream_uses_model_output_for_followup_question(monkeypatch) -> None:
    monkeypatch.setattr(
        streaming,
        "_collect_tool_results",
        lambda claim_id, user_content: (
            {
                "claim_id": claim_id,
                "status": "incomplete",
                "recent_messages": [{"role": "assistant", "content": "prior"}],
            },
            [{"tool": "get_chat_context", "result": {"claim_id": claim_id}}],
        ),
    )
    monkeypatch.setattr(
        streaming,
        "generate_chat_response",
        lambda **kwargs: ChatCompletionResult(
            model="huggingface/Qwen/Qwen2.5-72B-Instruct",
            content="Hi James,\n\nPlease send the police report.\n\nBest,\nClaims Team",
        ),
    )
    persisted: list[tuple[str, str, str, list[dict]]] = []
    monkeypatch.setattr(
        streaming,
        "persist_chat_message",
        lambda claim_id, role, content, tool_calls: persisted.append((claim_id, role, content, tool_calls)),
    )

    async def collect() -> list[dict]:
        return [event async for event in streaming.chat_stream("CLM-002", "what should i say?")]

    events = asyncio.run(collect())

    tool_names = [event["data"]["name"] for event in events if event["event"] == "tool_call"]
    assert "get_chat_context" in tool_names
    assert "llm_chat_completion" in tool_names
    token_text = "".join(event["data"] for event in events if event["event"] == "token")
    assert "Please send the police report." in token_text
    assert "compose_customer_followup" not in tool_names
    assert persisted[0][1] == "user"
    assert persisted[1][1] == "assistant"
    assert persisted[1][2].startswith("Hi James,")


def test_chat_stream_returns_error_event_when_no_model_is_available(monkeypatch) -> None:
    monkeypatch.setattr(
        streaming,
        "_collect_tool_results",
        lambda claim_id, user_content: (
            {"claim_id": claim_id, "status": "incomplete", "recent_messages": []},
            [{"tool": "get_chat_context", "result": {"claim_id": claim_id}}],
        ),
    )
    monkeypatch.setattr(
        streaming,
        "generate_chat_response",
        lambda **kwargs: (_ for _ in ()).throw(ChatModelError("No chat model credentials are configured.")),
    )
    persisted: list[tuple[str, str, str, list[dict]]] = []
    monkeypatch.setattr(
        streaming,
        "persist_chat_message",
        lambda claim_id, role, content, tool_calls: persisted.append((claim_id, role, content, tool_calls)),
    )

    async def collect() -> list[dict]:
        return [event async for event in streaming.chat_stream("CLM-002", "why?")]

    events = asyncio.run(collect())

    assert any(event["event"] == "error" for event in events)
    assert any(event["event"] == "done" for event in events)
    assert len(persisted) == 1
    assert persisted[0][1] == "user"
