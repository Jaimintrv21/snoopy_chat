from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional


class ActivityLog(ABC):
    @abstractmethod
    async def record_event(self, user_id: str, event_type: str,
                           details: dict | None = None, ip: str = "") -> str:
        ...

    @abstractmethod
    async def heartbeat(self, user_id: str, session_id: str) -> None:
        ...

    @abstractmethod
    async def get_online_users(self) -> list[dict]:
        ...

    @abstractmethod
    async def get_user_activity(self, user_id: str,
                                 start: Optional[datetime] = None,
                                 end: Optional[datetime] = None) -> dict:
        ...

    @abstractmethod
    async def get_active_sessions(self, user_id: str) -> list[dict]:
        ...

    @abstractmethod
    async def end_session(self, user_id: str, session_id: str = "") -> None:
        ...
