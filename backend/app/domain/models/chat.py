from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class ChatMode(str, Enum):
    CHAT = "chat"
    CODE = "code"


@dataclass
class Message:
    id: str = ""
    chat_id: str = ""
    role: str = ""  # user, assistant, system, tool
    content: str = ""
    model: str = ""
    pc_name: str = ""
    mode: ChatMode = ChatMode.CHAT
    tool_calls: list[dict] = field(default_factory=list)
    tool_call_id: str = ""
    usage: Optional[dict] = None
    rating: str = ""  # "", "like", "dislike"
    rating_tags: list[str] = field(default_factory=list)
    rating_correction: str = ""
    generation_stats: Optional[dict] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    edited_at: Optional[datetime] = None
    versions: list[dict] = field(default_factory=list)


@dataclass
class Chat:
    id: str = ""
    user_id: str = ""
    title: str = ""
    mode: ChatMode = ChatMode.CHAT
    model: str = ""
    project_id: str = ""
    pinned: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    message_count: int = 0
