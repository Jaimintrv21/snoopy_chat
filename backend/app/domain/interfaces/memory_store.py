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
    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        ...

    @abstractmethod
    async def delete_chat_memories(self, chat_id: str, user_id: str) -> int:
        ...

    @abstractmethod
    async def export_user_memories(self, user_id: str) -> dict:
        ...

    @abstractmethod
    async def import_user_memories(self, user_id: str, data: dict,
                                    mode: str = "merge") -> dict:
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        ...
