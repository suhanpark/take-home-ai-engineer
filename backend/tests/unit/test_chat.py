from __future__ import annotations

from backend.chat_llm import build_chat_messages, strip_think_blocks


def test_build_chat_messages_includes_claim_context_tool_results_and_history() -> None:
    messages = build_chat_messages(
        claim_id="CLM-002",
        user_content="what should i say?",
        claim_context={
            "claim_id": "CLM-002",
            "status": "incomplete",
            "documents": {"missing": ["police_report"]},
        },
        tool_results=[
            {"tool": "get_pending_customer_email", "result": {"id": 1}},
            {"tool": "check_required_docs", "result": {"missing": ["police_report"]}},
        ],
        history=[
            {"role": "user", "content": "previous question"},
            {"role": "assistant", "content": "previous answer"},
        ],
    )

    assert messages[0]["role"] == "system"
    assert "claim CLM-002" in messages[0]["content"]
    assert messages[1]["role"] == "user"
    assert '"tool": "check_required_docs"' in messages[1]["content"]
    assert '"police_report"' in messages[1]["content"]
    assert messages[2] == {"role": "user", "content": "previous question"}
    assert messages[3] == {"role": "assistant", "content": "previous answer"}
    assert messages[-1] == {"role": "user", "content": "what should i say?"}


def test_strip_think_blocks_removes_hidden_reasoning() -> None:
    content = (
        "<think>Internal reasoning that should not be shown.</think>\n"
        "Hi James,\n\nPlease send the police report.\n\nBest,\nClaims Team"
    )

    assert strip_think_blocks(content) == "Hi James,\n\nPlease send the police report.\n\nBest,\nClaims Team"
