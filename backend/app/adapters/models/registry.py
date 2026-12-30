from __future__ import annotations

import logging
import time
from typing import Optional

from ...domain.interfaces.model_registry import ModelRegistry, ModelInfo, ModelCategory
from .ollama_adapter import OllamaAdapter
from .llamacpp_adapter import LlamaCppAdapter

log = logging.getLogger(__name__)

_EMBED_KEYWORDS = {"embed", "embedding", "nomic-embed", "bge", "e5", "gte", "mxbai-embed"}
_CODING_KEYWORDS = {
    "code", "coder", "codestral", "starcoder", "deepseek-coder",
    "codellama", "wizardcoder", "phind", "mimo",
}


def _is_embedding_model(name: str, info: dict) -> bool:
    lower = name.lower()
    for kw in _EMBED_KEYWORDS:
        if kw in lower:
            return True
    family = info.get("family", "").lower()
    if "bert" in family or "embed" in family:
        return True
    return False


def _guess_category(name: str, info: dict) -> ModelCategory:
    lower = name.lower()
    for kw in _CODING_KEYWORDS:
        if kw in lower:
            return ModelCategory.CODING
    family = info.get("family", "").lower()
    if "code" in family:
        return ModelCategory.CODING
    return ModelCategory.CHAT


class InMemoryModelRegistry(ModelRegistry):
    def __init__(self):
        self._models: dict[str, ModelInfo] = {}
        self._ollama_adapters: list[OllamaAdapter] = []
        self._llamacpp: Optional[LlamaCppAdapter] = None
        self._category_overrides: dict[str, ModelCategory] = {}

    def add_ollama(self, adapter: OllamaAdapter, pc_name: str = "main") -> None:
        self._ollama_adapters.append(adapter)

    def set_llamacpp(self, adapter: LlamaCppAdapter) -> None:
        self._llamacpp = adapter

    async def discover_models(self) -> list[ModelInfo]:
        self._models.clear()
        discovered = []

        for adapter in self._ollama_adapters:
            pc = adapter._pc_name
            if not await adapter.is_available():
                log.warning("Ollama at %s not available", pc,
                           extra={"component": "model", "event": "discover_skip"})
                continue

            names = await adapter.list_models()
            for name in names:
                info = await adapter.get_model_info(name)
                if _is_embedding_model(name, info):
                    continue
                cat = self._category_overrides.get(name, _guess_category(name, info))
                base = dict(
                    name=name,
                    provider="ollama",
                    pc_name=pc,
                    size_bytes=info.get("size_bytes", 0),
                    parameter_count=info.get("parameter_count", ""),
                    context_length=info.get("context_length", 4096),
                    supports_tools=info.get("supports_tools", False),
                    quantization=info.get("quantization", ""),
                )
                model = ModelInfo(**base, category=cat)
                key = f"{pc}:{name}"
                self._models[key] = model
                discovered.append(model)

        if self._llamacpp and await self._llamacpp.is_available():
            for dir_name, cat in [("chat", ModelCategory.CHAT), ("coding", ModelCategory.CODING)]:
                for name in await self._llamacpp.list_models():
                    info = await self._llamacpp.get_model_info(name)
                    model = ModelInfo(
                        name=name,
                        category=cat,
                        provider="llamacpp",
                        pc_name="main",
                        size_bytes=info.get("size_bytes", 0),
                    )
                    key = f"main:{name}"
                    self._models[key] = model
                    discovered.append(model)

        log.info("Discovered %d models", len(discovered),
                 extra={"component": "model", "event": "discover_complete"})
        return discovered

    async def get_model(self, name: str, pc: str = "main") -> Optional[ModelInfo]:
        return self._models.get(f"{pc}:{name}")

    async def get_available_models(self, category: ModelCategory) -> list[ModelInfo]:
        results = [m for m in self._models.values() if m.category == category]
        if category == ModelCategory.CODING and not results:
            results = [m for m in self._models.values() if m.category == ModelCategory.CHAT]
        return results

    async def set_model_category(self, name: str, category: ModelCategory) -> None:
        self._category_overrides[name] = category
        for key, model in self._models.items():
            if model.name == name:
                self._models[key] = ModelInfo(
                    **{**model.__dict__, "category": category}
                )

    async def set_instinct(self, name: str, pc: str, instinct: int) -> None:
        key = f"{pc}:{name}"
        if key in self._models:
            m = self._models[key]
            self._models[key] = ModelInfo(**{**m.__dict__, "instinct": max(1, min(instinct, 10))})

    async def mark_busy(self, name: str, pc: str, user_id: str) -> None:
        key = f"{pc}:{name}"
        if key in self._models:
            m = self._models[key]
            users = list(m.active_users)
            if user_id not in users:
                users.append(user_id)
            at_capacity = len(users) >= m.instinct
            self._models[key] = ModelInfo(**{
                **m.__dict__,
                "active_users": users,
                "busy": at_capacity,
                "current_user": user_id,
                "busy_since": time.time() if at_capacity else m.busy_since or time.time(),
            })

    async def mark_free(self, name: str, pc: str, user_id: str = "") -> None:
        key = f"{pc}:{name}"
        if key in self._models:
            m = self._models[key]
            users = [u for u in m.active_users if u != user_id] if user_id else []
            self._models[key] = ModelInfo(**{
                **m.__dict__,
                "active_users": users,
                "busy": len(users) >= m.instinct,
                "current_user": users[-1] if users else "",
                "busy_since": m.busy_since if users else 0.0,
            })

    async def cleanup_stale(self, timeout: float = 60.0) -> list[str]:
        now = time.time()
        freed = []
        for key, m in list(self._models.items()):
            if m.active_users and m.busy_since > 0 and (now - m.busy_since) > timeout:
                self._models[key] = ModelInfo(**{
                    **m.__dict__,
                    "active_users": [],
                    "busy": False,
                    "current_user": "",
                    "busy_since": 0.0,
                })
                freed.append(m.name)
                log.info("Auto-freed stale model %s (busy %.0fs)", m.name, now - m.busy_since,
                         extra={"component": "model", "event": "stale_cleanup"})
        return freed

    async def get_status(self) -> dict:
        models = list(self._models.values())
        chat_models = [m for m in models if m.category == ModelCategory.CHAT]
        coding_models = [m for m in models if m.category == ModelCategory.CODING]
        if not coding_models:
            coding_models = chat_models
        return {
            "total": len(models),
            "chat": {
                "total": len(chat_models),
                "available": [m.name for m in chat_models if m.has_capacity],
                "busy": [{"name": m.name, "user": m.current_user, "pc": m.pc_name,
                          "active": len(m.active_users), "instinct": m.instinct}
                         for m in chat_models if not m.has_capacity],
            },
            "coding": {
                "total": len(coding_models),
                "available": [m.name for m in coding_models if m.has_capacity],
                "busy": [{"name": m.name, "user": m.current_user, "pc": m.pc_name,
                          "active": len(m.active_users), "instinct": m.instinct}
                         for m in coding_models if not m.has_capacity],
            },
        }

    def get_provider(self, model_name: str, pc: str = "main") -> Optional[OllamaAdapter | LlamaCppAdapter]:
        key = f"{pc}:{model_name}"
        info = self._models.get(key)
        if not info:
            return None
        if info.provider == "ollama":
            for adapter in self._ollama_adapters:
                if adapter._pc_name == pc:
                    return adapter
        if info.provider == "llamacpp":
            return self._llamacpp
        return None
