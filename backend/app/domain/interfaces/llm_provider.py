from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncIterator, Optional


@dataclass
class ChatMessage:
    role: str  # system, user, assistant, tool
    content: str
    tool_calls: list[dict] = field(default_factory=list)
    tool_call_id: str = ""
    name: str = ""


@dataclass
class GenerationOptions:
    temperature: float = 0.7
    top_p: float = 0.9
    max_tokens: int = 4096
    stop: list[str] = field(default_factory=list)
    tools: list[dict] = field(default_factory=list)
    num_ctx: int = 4096
    num_gpu: int = -1  # -1 = all layers on GPU
    use_flash_attention: bool = True


@dataclass
class StreamChunk:
    text: str = ""
    done: bool = False
    tool_call: Optional[dict] = None
    usage: Optional[dict] = None


@dataclass
class GenerationStats:
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    load_time_ms: float = 0
    first_token_ms: float = 0
    tokens_per_second: float = 0
    pc_name: str = ""


class LLMProvider(ABC):
    @abstractmethod
    async def generate_stream(
        self,
        model: str,
        messages: list[ChatMessage],
        options: GenerationOptions | None = None,
    ) -> AsyncIterator[StreamChunk]:
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        ...

    @abstractmethod
    async def list_models(self) -> list[str]:
        ...

    @abstractmethod
    async def get_model_info(self, model: str) -> dict:
        ...

    @abstractmethod
    async def stop_generation(self, model: str) -> None:
        ...

    @abstractmethod
    def provider_name(self) -> str:
        ...
