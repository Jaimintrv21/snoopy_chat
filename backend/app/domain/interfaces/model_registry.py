from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ModelCategory(str, Enum):
    CHAT = "chat"
    CODING = "coding"


@dataclass
class ModelInfo:
    name: str
    category: ModelCategory
    provider: str  # "ollama" or "llamacpp"
    pc_name: str = "main"
    size_bytes: int = 0
    parameter_count: str = ""
    context_length: int = 4096
    supports_tools: bool = False
    quantization: str = ""
    loaded: bool = False
    busy: bool = False
    current_user: str = ""
    instinct: int = 1
    busy_since: float = 0.0
    active_users: list = field(default_factory=list)

    @property
    def has_capacity(self) -> bool:
        return len(self.active_users) < self.instinct


class ModelRegistry(ABC):
    @abstractmethod
    async def discover_models(self) -> list[ModelInfo]:
        ...

    @abstractmethod
    async def get_model(self, name: str, pc: str = "main") -> Optional[ModelInfo]:
        ...

    @abstractmethod
    async def get_available_models(self, category: ModelCategory) -> list[ModelInfo]:
        ...

    @abstractmethod
    async def set_model_category(self, name: str, category: ModelCategory) -> None:
        ...

    @abstractmethod
    async def set_instinct(self, name: str, pc: str, instinct: int) -> None:
        ...

    @abstractmethod
    async def mark_busy(self, name: str, pc: str, user_id: str) -> None:
        ...

    @abstractmethod
    async def mark_free(self, name: str, pc: str) -> None:
        ...

    @abstractmethod
    async def get_status(self) -> dict:
        ...
