from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from ...domain.interfaces.memory_store import MemoryStore
from ...domain.interfaces.llm_provider import ChatMessage

log = logging.getLogger(__name__)

EXTRACT_SYSTEM_PROMPT = """Extract durable facts from this conversation that would be useful to remember in future conversations. Focus on:
- User preferences and decisions
- Project details, architecture choices
- Technical constraints or requirements
- Named entities (people, tools, services, files)

Output each fact on its own line, prefixed with "FACT: ".
Output each entity on its own line, prefixed with "ENTITY: name | type" (types: person, tool, service, file, concept, project).
Output each relationship on its own line, prefixed with "REL: entity1 | relationship | entity2".

Only extract genuinely durable information. Skip greetings, small talk, and ephemeral details.
If there are no durable facts, output "NONE"."""

SECRET_PATTERNS = [
    re.compile(r"password\s*[:=]\s*\S+", re.I),
    re.compile(r"secret\s*[:=]\s*\S+", re.I),
    re.compile(r"api[_-]?key\s*[:=]\s*\S+", re.I),
    re.compile(r"token\s*[:=]\s*\S+", re.I),
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),
    re.compile(r"ghp_[a-zA-Z0-9]{36}"),
]


def contains_secret(text: str) -> bool:
    return any(p.search(text) for p in SECRET_PATTERNS)


class FactExtractor:
    def __init__(self, memory_store: MemoryStore, llm_provider: Any = None, model: str = "",
                 registry: Any = None):
        self._store = memory_store
        self._llm = llm_provider
        self._model = model
        self._registry = registry
        self._queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=100)
        self._running = False
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._process_loop())
        log.info("Fact extractor started",
                 extra={"component": "memory", "event": "extractor_started"})

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()

    async def enqueue(self, user_id: str, chat_id: str, messages: list[dict]) -> None:
        if not self._running:
            return
        try:
            self._queue.put_nowait({
                "user_id": user_id,
                "chat_id": chat_id,
                "messages": messages,
            })
        except asyncio.QueueFull:
            log.warning("Extraction queue full, dropping request",
                        extra={"component": "memory", "event": "queue_full"})

    async def _process_loop(self) -> None:
        while self._running:
            try:
                item = await asyncio.wait_for(self._queue.get(), timeout=5.0)
                await self._extract(item)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.exception("Extraction error: %s", e,
                              extra={"component": "memory", "event": "extract_error"})

    async def _resolve_model(self) -> tuple[Any, str]:
        if self._llm and self._model:
            return self._llm, self._model
        if self._registry:
            try:
                from ...domain.interfaces import ModelCategory
                available = await self._registry.get_available_models(ModelCategory.CHAT)
                available = [m for m in available if m.has_capacity]
                if available:
                    model_name = available[0].name
                    pc_name = available[0].pc_name
                    provider = self._registry.get_provider(model_name, pc_name)
                    if provider:
                        return provider, model_name
            except Exception:
                pass
        return None, ""

    async def _extract(self, item: dict) -> None:
        user_id = item["user_id"]
        chat_id = item["chat_id"]
        messages = item["messages"]

        if not messages:
            return

        conversation = self._format_messages(messages)

        llm, model = await self._resolve_model()
        if llm and model:
            try:
                response_parts: list[str] = []
                async for chunk in llm.generate_stream(
                    model,
                    [
                        ChatMessage(role="system", content=EXTRACT_SYSTEM_PROMPT),
                        ChatMessage(role="user", content=conversation),
                    ],
                ):
                    if chunk.text:
                        response_parts.append(chunk.text)
                response = "".join(response_parts)
                if response and "[Model error" not in response and "[Connection error" not in response:
                    await self._parse_and_store(response, user_id, chat_id)
                    return
            except Exception as e:
                log.warning("LLM extraction failed, using fallback: %s", e,
                            extra={"component": "memory", "event": "extract_fallback"})

        await self._fallback_extract(messages, user_id, chat_id)

    def _format_messages(self, messages: list[dict]) -> str:
        parts = []
        for msg in messages[-30:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if isinstance(content, str) and content.strip():
                parts.append(f"{role}: {content[:500]}")
        return "\n".join(parts)

    async def _parse_and_store(self, response: str, user_id: str, chat_id: str) -> None:
        if "NONE" in response.strip():
            return

        entity_ids: dict[str, str] = {}

        for line in response.splitlines():
            line = line.strip()

            if line.startswith("FACT: "):
                fact = line[6:].strip()
                if fact and not contains_secret(fact):
                    await self._store.store_memory(
                        user_id=user_id,
                        content=fact,
                        source_chat_id=chat_id,
                    )

            elif line.startswith("ENTITY: "):
                parts = line[8:].split("|")
                if len(parts) >= 2:
                    name = parts[0].strip()
                    etype = parts[1].strip()
                    if name:
                        eid = await self._store.store_entity(
                            user_id=user_id, name=name, entity_type=etype,
                        )
                        entity_ids[name.lower()] = eid

            elif line.startswith("REL: "):
                parts = line[5:].split("|")
                if len(parts) >= 3:
                    src_name = parts[0].strip().lower()
                    rel = parts[1].strip().upper().replace(" ", "_")
                    tgt_name = parts[2].strip().lower()
                    src_id = entity_ids.get(src_name)
                    tgt_id = entity_ids.get(tgt_name)
                    if src_id and tgt_id:
                        await self._store.link_nodes(
                            src_id, tgt_id, "RELATED_TO", user_id,
                        )

    async def _fallback_extract(self, messages: list[dict], user_id: str, chat_id: str) -> None:
        user_messages = [m for m in messages if m.get("role") == "user"]
        for msg in user_messages[-5:]:
            content = msg.get("content", "")
            if not isinstance(content, str) or len(content) < 15:
                continue
            if contains_secret(content):
                continue

            sentences = re.split(r"[.!?]\s+", content)
            for sentence in sentences:
                sentence = sentence.strip()
                if len(sentence) > 20 and any(kw in sentence.lower() for kw in
                    ["prefer", "always", "never", "use", "want", "need",
                     "architecture", "stack", "framework", "database",
                     "deploy", "config", "setting", "model", "build",
                     "create", "make", "fix", "change", "update", "add",
                     "tell", "explain", "how", "what", "show", "help"]):
                    await self._store.store_memory(
                        user_id=user_id,
                        content=sentence[:300],
                        source_chat_id=chat_id,
                        metadata={"source": "fallback"},
                    )
