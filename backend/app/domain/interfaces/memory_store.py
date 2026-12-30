from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class MemoryStore(ABC):
    @abstractmethod
    async def store_memory(self, user_id: str, content: str, source_chat_id: str = "",
                           source_message_id: str = "", metadata: dict | None = None) -> str:
        ...

    @abstractmethod
    async def search(self, user_id: str, query: str, limit: int = 10) -> list[dict]:
        ...

    @abstractmethod
    async def get_memory(self, memory_id: str, user_id: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def update_memory(self, memory_id: str, user_id: str, content: str) -> bool:
        ...

    @abstractmethod
    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        ...

    @abstractmethod
    async def delete_chat_memories(self, chat_id: str, user_id: str) -> int:
        ...

    @abstractmethod
    async def store_entity(self, user_id: str, name: str, entity_type: str,
                           properties: dict | None = None) -> str:
        ...

    @abstractmethod
    async def link_nodes(self, source_id: str, target_id: str, rel_type: str,
                         user_id: str, properties: dict | None = None) -> bool:
        ...

    @abstractmethod
    async def get_related(self, node_id: str, user_id: str, hops: int = 2) -> list[dict]:
        ...

    @abstractmethod
    async def store_chat_summary(self, user_id: str, chat_id: str,
                                  project_id: str, summary: str,
                                  message_count: int) -> bool:
        ...

    @abstractmethod
    async def get_recent_summaries(self, user_id: str, exclude_chat_id: str = "",
                                    project_id: str = "", limit: int = 4) -> list[dict]:
        ...

    @abstractmethod
    async def export_user_memories(self, user_id: str) -> dict:
        ...

    @abstractmethod
    async def import_user_memories(self, user_id: str, data: dict,
                                    mode: str = "merge") -> dict:
        ...

    @abstractmethod
    async def rebuild_graph(self, user_id: str) -> int:
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        ...
