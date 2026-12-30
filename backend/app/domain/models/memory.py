from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class NodeType(str, Enum):
    USER = "User"
    PROJECT = "Project"
    CHAT = "Chat"
    MESSAGE = "Message"
    MEMORY = "Memory"
    ENTITY = "Entity"
    FILE = "File"
    SKILL = "Skill"


class RelType(str, Enum):
    OWNS = "OWNS"
    IN_PROJECT = "IN_PROJECT"
    HAS_MESSAGE = "HAS_MESSAGE"
    MENTIONS = "MENTIONS"
    DERIVED_FROM = "DERIVED_FROM"
    RELATED_TO = "RELATED_TO"


@dataclass
class MemoryNode:
    id: str = ""
    user_id: str = ""
    content: str = ""
    source_chat_id: str = ""
    source_message_id: str = ""
    created_at: str = ""
    updated_at: str = ""
    embedding: list[float] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class EntityNode:
    id: str = ""
    user_id: str = ""
    name: str = ""
    entity_type: str = ""
    properties: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""


@dataclass
class Relationship:
    source_id: str = ""
    target_id: str = ""
    rel_type: str = ""
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatSummary:
    chat_id: str = ""
    user_id: str = ""
    project_id: str = ""
    summary: str = ""
    updated_at: str = ""
    message_count: int = 0


@dataclass
class MemorySearchResult:
    memory: MemoryNode
    score: float = 0.0
    related_entities: list[EntityNode] = field(default_factory=list)
    source: str = ""


@dataclass
class ContextUsed:
    memories: list[MemorySearchResult] = field(default_factory=list)
    chat_summaries: list[ChatSummary] = field(default_factory=list)
    token_count: int = 0


@dataclass
class MemoryExport:
    version: str = "1.0"
    user_id: str = ""
    exported_at: str = ""
    memories: list[dict] = field(default_factory=list)
    entities: list[dict] = field(default_factory=list)
    relationships: list[dict] = field(default_factory=list)
    chat_summaries: list[dict] = field(default_factory=list)
