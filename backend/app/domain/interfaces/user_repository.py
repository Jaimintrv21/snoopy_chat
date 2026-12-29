from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class UserRepository(ABC):
    @abstractmethod
    async def create_user(self, username: str, password: str, first_name: str = "",
                          surname: str = "", email: str = "", role: str = "user") -> dict:
        ...

    @abstractmethod
    async def get_user(self, user_id: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def get_by_username(self, username: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def update_user(self, user_id: str, **fields) -> bool:
        ...

    @abstractmethod
    async def delete_user(self, user_id: str) -> bool:
        ...

    @abstractmethod
    async def list_users(self, skip: int = 0, limit: int = 50,
                         search: str = "", sort_by: str = "created_at",
                         sort_dir: int = -1) -> tuple[list[dict], int]:
        ...

    @abstractmethod
    async def count_users(self) -> int:
        ...

    @abstractmethod
    async def verify_password(self, user_id: str, password: str) -> bool:
        ...

    @abstractmethod
    async def set_password(self, user_id: str, password: str,
                           temporary: bool = False) -> bool:
        ...

    @abstractmethod
    async def record_login_attempt(self, username: str, success: bool, ip: str = "") -> None:
        ...

    @abstractmethod
    async def get_failed_attempts(self, username: str) -> int:
        ...

    @abstractmethod
    async def clear_failed_attempts(self, username: str) -> None:
        ...
