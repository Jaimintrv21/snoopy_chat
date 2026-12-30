from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from ...domain.interfaces.memory_store import MemoryStore
from ...domain.models.memory import ContextUsed, MemorySearchResult, MemoryNode, ChatSummary
from .summarizer import build_summary_context

log = logging.getLogger(__name__)

MAX_CONTEXT_TOKENS = 1000


class MemoryRetriever:
    def __init__(self, memory_store: MemoryStore):
        self._store = memory_store

    async def build_context(
        self, user_id: str, query: str,
        chat_id: str = "", project_id: str = "",
        max_memories: int = 5, max_summaries: int = 4,
    ) -> ContextUsed:
        context = ContextUsed()

        if not await self._store.is_available():
            return context

        memories = await self._store.search(user_id, query, limit=max_memories)
        for mem in memories:
            node = MemoryNode(
                id=mem.get("id", ""),
                user_id=user_id,
                content=mem.get("content", ""),
                source_chat_id=mem.get("source_chat_id", ""),
                created_at=mem.get("created_at", ""),
            )

            related_entities = []
            try:
                related = await self._store.get_related(node.id, user_id, hops=2)
                for r in related:
                    from ...domain.models.memory import EntityNode
                    related_entities.append(EntityNode(
                        id=r.get("id", ""),
                        user_id=user_id,
                        name=r.get("name", ""),
                        entity_type=r.get("type", ""),
                    ))
            except Exception:
                pass

            context.memories.append(MemorySearchResult(
                memory=node,
                score=mem.get("score", 0.0),
                related_entities=related_entities,
                source="graph",
            ))

        summaries_raw = await self._store.get_recent_summaries(
            user_id, exclude_chat_id=chat_id, project_id=project_id,
            limit=max_summaries,
        )
        for s in summaries_raw:
            context.chat_summaries.append(ChatSummary(
                chat_id=s.get("chat_id", ""),
                user_id=user_id,
                project_id=s.get("project_id", ""),
                summary=s.get("summary", ""),
                updated_at=s.get("updated_at", ""),
                message_count=s.get("message_count", 0),
            ))

        context.token_count = self._estimate_tokens(context)
        return context

    def format_for_prompt(self, context: ContextUsed) -> str:
        if not context.memories and not context.chat_summaries:
            return ""

        parts = []

        if context.memories:
            parts.append("Relevant memories:")
            for mr in context.memories:
                parts.append(f"- {mr.memory.content}")
                for ent in mr.related_entities[:3]:
                    parts.append(f"  (related: {ent.name} [{ent.entity_type}])")

        if context.chat_summaries:
            summary_text = build_summary_context(
                [{"summary": s.summary} for s in context.chat_summaries],
                token_budget=300,
            )
            if summary_text:
                parts.append(summary_text)

        return "\n".join(parts)

    def _estimate_tokens(self, context: ContextUsed) -> int:
        total = 0
        for mr in context.memories:
            total += len(mr.memory.content.split())
        for s in context.chat_summaries:
            total += len(s.summary.split())
        return total

    def to_dict(self, context: ContextUsed) -> dict:
        return {
            "memories": [
                {
                    "id": mr.memory.id,
                    "content": mr.memory.content,
                    "score": mr.score,
                    "source_chat_id": mr.memory.source_chat_id,
                    "related_entities": [
                        {"id": e.id, "name": e.name, "type": e.entity_type}
                        for e in mr.related_entities
                    ],
                }
                for mr in context.memories
            ],
            "chat_summaries": [
                {
                    "chat_id": s.chat_id,
                    "summary": s.summary,
                    "message_count": s.message_count,
                }
                for s in context.chat_summaries
            ],
            "token_count": context.token_count,
        }
