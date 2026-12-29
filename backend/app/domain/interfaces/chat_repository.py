from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class ChatRepository(ABC):
    @abstractmethod
    async def create_chat(self, user_id: str, title: str, mode: str = "chat",
                          project_id: str = "") -> dict:
        ...

    @abstractmethod
    async def get_chat(self, chat_id: str, user_id: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def list_chats(self, user_id: str, project_id: str = "",
                         skip: int = 0, limit: int = 50) -> list[dict]:
        ...

    @abstractmethod
    async def update_chat(self, chat_id: str, user_id: str, **fields) -> bool:
        ...

    @abstractmethod
    async def delete_chat(self, chat_id: str, user_id: str) -> bool:
        ...

    @abstractmethod
    async def add_message(self, chat_id: str, user_id: str, message: dict) -> dict:
        ...

    @abstractmethod
    async def get_messages(self, chat_id: str, user_id: str,
                           skip: int = 0, limit: int = 100) -> list[dict]:
        ...

    @abstractmethod
    async def update_message(self, chat_id: str, message_id: str,
                             user_id: str, **fields) -> bool:
        ...
