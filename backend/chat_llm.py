from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from time import perf_counter

from backend.prompt_registry import get as get_prompt


log = logging.getLogger(__name__)

DEFAULT_PRIMARY_MODEL = "huggingface/Qwen/Qwen2.5-72B-Instruct"


class ChatModelError(RuntimeError):
    """Raised when no chat model can produce a response."""


@dataclass
class ChatCompletionResult:
    model: str
    content: str


def strip_think_blocks(content: str) -> str:
    """Remove hidden reasoning blocks emitted inside <think> tags."""
    without_blocks = re.sub(r"<think\b[^>]*>.*?</think>", "", content, flags=re.IGNORECASE | re.DOTALL)
    without_tags = re.sub(r"</?think\b[^>]*>", "", without_blocks, flags=re.IGNORECASE)
    return without_tags.strip()


def _message_content(payload: object) -> str:
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, list):
        parts: list[str] = []
        for item in payload:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)
    return str(payload)


def _configured_models() -> list[tuple[str, str]]:
    primary_model = (
        os.getenv("BYLLM_TEXT_MODEL")
        or os.getenv("BYLLM_PRIMARY_MODEL")
        or DEFAULT_PRIMARY_MODEL
    )
    fallback_model = os.getenv("BYLLM_TEXT_FALLBACK") or os.getenv("BYLLM_FALLBACK_MODEL")
    candidates = [(primary_model, "HF_TOKEN")]
    if fallback_model:
        candidates.append((fallback_model, "GROQ_API_KEY"))

    resolved: list[tuple[str, str]] = []
    seen: set[str] = set()
    for model, env_var in candidates:
        if model in seen:
            continue
        seen.add(model)
        if os.getenv(env_var):
            resolved.append((model, env_var))
    return resolved


def build_chat_messages(
    *,
    claim_id: str,
    user_content: str,
    claim_context: dict,
    tool_results: list[dict],
    history: list[dict],
) -> list[dict[str, str]]:
    system_prompt = get_prompt("chat_system", claim_id=claim_id)
    context_payload = {
        "claim_context": claim_context,
        "tool_results": tool_results,
    }
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                "Live claim context JSON follows. Use it as the authoritative state.\n"
                f"{json.dumps(context_payload, indent=2)}"
            ),
        },
    ]
    for message in history[-8:]:
        role = message.get("role")
        content = message.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_content})
    return messages


def generate_chat_response(
    *,
    claim_id: str,
    user_content: str,
    claim_context: dict,
    tool_results: list[dict],
    history: list[dict],
    request_id: str,
) -> ChatCompletionResult:
    from litellm import completion

    models = _configured_models()
    if not models:
        raise ChatModelError(
            "No chat model credentials are configured. Set HF_TOKEN for the primary model, and optionally configure a fallback model credential."
        )

    messages = build_chat_messages(
        claim_id=claim_id,
        user_content=user_content,
        claim_context=claim_context,
        tool_results=tool_results,
        history=history,
    )
    last_error: Exception | None = None

    for model, env_var in models:
        started = perf_counter()
        log.info(
            "chat model request started request_id=%s claim_id=%s model=%s credential=%s",
            request_id,
            claim_id,
            model,
            env_var,
        )
        try:
            response = completion(
                model=model,
                messages=messages,
                temperature=0.1,
            )
        except Exception as exc:  # pragma: no cover - provider failures are runtime concerns
            last_error = exc
            log.warning(
                "chat model request failed request_id=%s claim_id=%s model=%s elapsed_ms=%s error=%s",
                request_id,
                claim_id,
                model,
                round((perf_counter() - started) * 1000, 1),
                exc,
            )
            continue

        raw_content = _message_content(response.choices[0].message.content).strip()
        content = strip_think_blocks(raw_content)
        if content:
            log.info(
                "chat model request completed request_id=%s claim_id=%s model=%s chars=%s raw_chars=%s elapsed_ms=%s",
                request_id,
                claim_id,
                model,
                len(content),
                len(raw_content),
                round((perf_counter() - started) * 1000, 1),
            )
            return ChatCompletionResult(model=model, content=content)

        log.warning(
            "chat model request returned empty content request_id=%s claim_id=%s model=%s raw_chars=%s elapsed_ms=%s",
            request_id,
            claim_id,
            model,
            len(raw_content),
            round((perf_counter() - started) * 1000, 1),
        )

    if last_error is not None:
        raise ChatModelError(f"All configured chat models failed. Last error: {last_error}") from last_error
    raise ChatModelError("All configured chat models returned empty responses.")
