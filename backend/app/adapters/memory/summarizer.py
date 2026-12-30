from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

MAX_SUMMARY_TOKENS = 200
SUMMARY_SYSTEM_PROMPT = """Summarize this conversation in 2-3 sentences, focusing on the key topics discussed and any decisions or outcomes. Be concise."""


async def summarize_chat_messages(
    messages: list[dict[str, Any]],
    llm_provider: Any = None,
    model: str = "",
) -> str:
    if not messages:
        return ""

    text_parts = []
    for msg in messages[-20:]:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if isinstance(content, str) and content.strip():
            text_parts.append(f"{role}: {content[:300]}")

    conversation = "\n".join(text_parts)

    if llm_provider and model:
        try:
            response = await llm_provider.generate(
                model=model,
                messages=[
                    {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                    {"role": "user", "content": conversation},
                ],
            )
            if isinstance(response, str):
                return response[:500]
        except Exception as e:
            log.warning("LLM summarization failed, using fallback: %s", e,
                        extra={"component": "memory", "event": "summarize_fallback"})

    return _fallback_summarize(messages)


def _fallback_summarize(messages: list[dict]) -> str:
    if not messages:
        return ""

    user_messages = [m for m in messages if m.get("role") == "user"]
    if not user_messages:
        return "Empty conversation"

    topics = []
    for msg in user_messages[:5]:
        content = msg.get("content", "")
        if isinstance(content, str) and content.strip():
            first_line = content.strip().split("\n")[0][:100]
            topics.append(first_line)

    if len(topics) == 1:
        return f"Discussion about: {topics[0]}"

    return "Topics discussed: " + "; ".join(topics[:3])


def build_summary_context(summaries: list[dict], token_budget: int = 500) -> str:
    if not summaries:
        return ""

    parts = ["Recent conversations:"]
    tokens_used = 3

    for s in summaries:
        summary_text = s.get("summary", "")
        estimated_tokens = len(summary_text.split())
        if tokens_used + estimated_tokens > token_budget:
            break
        parts.append(f"- {summary_text}")
        tokens_used += estimated_tokens

    return "\n".join(parts)
