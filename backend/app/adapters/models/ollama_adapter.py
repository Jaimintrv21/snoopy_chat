from __future__ import annotations

import json
import logging
import time
from typing import AsyncIterator, Optional

import httpx

from ...domain.interfaces.llm_provider import (
    LLMProvider, ChatMessage, GenerationOptions, StreamChunk, GenerationStats,
)

log = logging.getLogger(__name__)


class OllamaAdapter(LLMProvider):
    def __init__(self, host: str = "http://127.0.0.1:11435", pc_name: str = "main"):
        self._host = host.rstrip("/")
        self._pc_name = pc_name
        self._client = httpx.AsyncClient(base_url=self._host, timeout=300)

    async def generate_stream(
        self,
        model: str,
        messages: list[ChatMessage],
        options: GenerationOptions | None = None,
    ) -> AsyncIterator[StreamChunk]:
        opts = options or GenerationOptions()
        payload = {
            "model": model,
            "messages": [
                {"role": m.role, "content": m.content}
                for m in messages
            ],
            "stream": True,
            "options": {
                "temperature": opts.temperature,
                "top_p": opts.top_p,
                "num_predict": opts.max_tokens,
                "num_ctx": opts.num_ctx,
                "num_gpu": opts.num_gpu,
            },
        }
        if opts.use_flash_attention:
            payload["options"]["flash_attn"] = True
        if opts.tools:
            payload["tools"] = opts.tools
        if opts.stop:
            payload["options"]["stop"] = opts.stop

        start = time.monotonic()
        first_token_time = 0.0
        total_tokens = 0

        try:
            async with self._client.stream("POST", "/api/chat", json=payload) as resp:
                if resp.status_code != 200:
                    await resp.aread()
                    body = resp.text[:200]
                    log.error("Ollama HTTP %s: %s", resp.status_code, body,
                             extra={"component": "model", "event": "ollama_error", "model": model})
                    yield StreamChunk(text=f"\n[Model error: {resp.status_code}] {body}", done=True)
                    return
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)

                    if data.get("done", False):
                        elapsed = time.monotonic() - start
                        usage = {
                            "prompt_tokens": data.get("prompt_eval_count", 0),
                            "completion_tokens": data.get("eval_count", 0),
                            "total_tokens": (data.get("prompt_eval_count", 0) +
                                           data.get("eval_count", 0)),
                        }
                        tps = 0.0
                        eval_dur = data.get("eval_duration", 0)
                        if eval_dur > 0:
                            tps = data.get("eval_count", 0) / (eval_dur / 1e9)

                        yield StreamChunk(
                            done=True,
                            usage={
                                **usage,
                                "load_time_ms": data.get("load_duration", 0) / 1e6,
                                "first_token_ms": first_token_time * 1000 if first_token_time else 0,
                                "tokens_per_second": round(tps, 1),
                                "total_time_ms": elapsed * 1000,
                                "pc_name": self._pc_name,
                            },
                        )
                        return

                    msg = data.get("message", {})
                    text = msg.get("content", "")
                    if text:
                        if first_token_time == 0:
                            first_token_time = time.monotonic() - start
                        total_tokens += 1
                        yield StreamChunk(text=text)

                    tool_calls = msg.get("tool_calls")
                    if tool_calls:
                        for tc in tool_calls:
                            yield StreamChunk(tool_call=tc)

        except httpx.HTTPStatusError as e:
            body = e.response.text[:200] if e.response else ""
            log.error("Ollama HTTP error: %s — %s", e, body,
                     extra={"component": "model", "event": "ollama_error", "model": model})
            yield StreamChunk(text=f"\n[Model error: {e.response.status_code}] {body}", done=True)
        except Exception as e:
            log.error("Ollama stream error: %s", e, exc_info=True,
                     extra={"component": "model", "event": "ollama_error", "model": model})
            yield StreamChunk(text=f"\n[Connection error: {e}]", done=True)

    async def is_available(self) -> bool:
        try:
            resp = await self._client.get("/api/tags")
            return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        try:
            resp = await self._client.get("/api/tags")
            resp.raise_for_status()
            data = resp.json()
            names = []
            for m in data.get("models", []):
                name = m.get("name", "")
                if name and not name.endswith(("-cloud", ":cloud")):
                    names.append(name)
            return names
        except Exception as e:
            log.warning("Failed to list Ollama models: %s", e,
                       extra={"component": "model", "event": "ollama_list_fail"})
            return []

    async def get_model_info(self, model: str) -> dict:
        try:
            resp = await self._client.post("/api/show", json={"name": model})
            resp.raise_for_status()
            data = resp.json()
            details = data.get("details", {})
            params = data.get("model_info", {})

            context_length = 4096
            for key, val in params.items():
                if "context" in key.lower() and isinstance(val, (int, float)):
                    context_length = int(val)
                    break

            return {
                "name": model,
                "size_bytes": data.get("size", 0),
                "parameter_count": details.get("parameter_size", ""),
                "quantization": details.get("quantization_level", ""),
                "family": details.get("family", ""),
                "context_length": context_length,
                "supports_tools": "tools" in str(data.get("template", "")),
            }
        except Exception as e:
            log.warning("Failed to get model info for %s: %s", model, e)
            return {"name": model}

    async def stop_generation(self, model: str) -> None:
        pass

    def provider_name(self) -> str:
        return f"ollama@{self._pc_name}"

    async def close(self) -> None:
        await self._client.aclose()
