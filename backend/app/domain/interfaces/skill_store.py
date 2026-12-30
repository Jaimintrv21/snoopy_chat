from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class SkillStore(ABC):
    @abstractmethod
    async def save_skill(self, skill_data: dict) -> str:
        ...

    @abstractmethod
    async def get_skill(self, skill_id: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def get_skill_by_name(self, name: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def list_skills(self, status: str = "") -> list[dict]:
        ...

    @abstractmethod
    async def update_skill(self, skill_id: str, updates: dict) -> bool:
        ...

    @abstractmethod
    async def delete_skill(self, skill_id: str) -> bool:
        ...

    @abstractmethod
    async def enable_skill(self, skill_id: str) -> bool:
        ...

    @abstractmethod
    async def disable_skill(self, skill_id: str) -> bool:
        ...
