from __future__ import annotations

import json
import logging
import subprocess
import time
from pathlib import Path
from typing import AsyncIterator, Optional

import httpx

from ...domain.interfaces.llm_provider import (
    LLMProvider, ChatMessage, GenerationOptions, StreamChunk,
)

log = logging.getLogger(__name__)


class LlamaCppAdapter(LLMProvider):
    def __init__(self, llama_server_path: str, models_dir: str, port_start: int = 8100):
        self._server_path = llama_server_path
        self._models_dir = Path(models_dir)
        self._port_start = port_start
        self._processes: dict[str, subprocess.Popen] = {}
        self._ports: dict[str, int] = {}
        self._next_port = port_start

    def _get_port(self, model: str) -> int:
        if model not in self._ports:
            self._ports[model] = self._next_port
            self._next_port += 1
        return self._ports[model]

    async def _ensure_running(self, model_path: str) -> str:
        model_name = Path(model_path).stem
        if model_name in self._processes:
            proc = self._processes[model_name]
            if proc.poll() is None:
                return f"http://127.0.0.1:{self._ports[model_name]}"

        port = self._get_port(model_name)
        cmd = [
            self._server_path,
            "-m", model_path,
            "--host", "127.0.0.1",
            "--port", str(port),
            "-ngl", "99",
            "--ctx-size", "4096",
        ]

        log.info("Starting llama-server for %s on port %d", model_name, port,
                 extra={"component": "model", "event": "llamacpp_start"})

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
        self._processes[model_name] = proc

        client = httpx.AsyncClient(timeout=60)
        for _ in range(60):
            try:
                resp = await client.get(f"http://127.0.0.1:{port}/health")
                if resp.status_code == 200:
                    await client.aclose()
                    return f"http://127.0.0.1:{port}"
            except Exception:
                pass
            import asyncio
            await asyncio.sleep(1)

        await client.aclose()
        raise RuntimeError(f"llama-server failed to start for {model_name}")

    async def generate_stream(
        self,
        model: str,
        messages: list[ChatMessage],
        options: GenerationOptions | None = None,
    ) -> AsyncIterator[StreamChunk]:
        opts = options or GenerationOptions()
        model_path = str(self._models_dir / model)
        if not Path(model_path).exists():
            yield StreamChunk(text=f"[Model file not found: {model}]", done=True)
            return

        try:
            base_url = await self._ensure_running(model_path)
        except RuntimeError as e:
            yield StreamChunk(text=f"[{e}]", done=True)
            return

        payload = {
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": opts.temperature,
            "top_p": opts.top_p,
            "max_tokens": opts.max_tokens,
            "stream": True,
        }
        if opts.stop:
            payload["stop"] = opts.stop

        start = time.monotonic()
        first_token_time = 0.0

        async with httpx.AsyncClient(timeout=300) as client:
            try:
                async with client.stream("POST", f"{base_url}/v1/chat/completions",
                                          json=payload) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            elapsed = time.monotonic() - start
                            yield StreamChunk(
                                done=True,
                                usage={
                                    "total_time_ms": elapsed * 1000,
                                    "first_token_ms": first_token_time * 1000 if first_token_time else 0,
                                },
                            )
                            return
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        text = delta.get("content", "")
                        if text:
                            if first_token_time == 0:
                                first_token_time = time.monotonic() - start
                            yield StreamChunk(text=text)
            except Exception as e:
                log.error("llama.cpp stream error: %s", e, exc_info=True,
                         extra={"component": "model", "event": "llamacpp_error"})
                yield StreamChunk(text=f"\n[Error: {e}]", done=True)

    async def is_available(self) -> bool:
        return Path(self._server_path).exists() if self._server_path else False

    async def list_models(self) -> list[str]:
        if not self._models_dir.exists():
            return []
        return [
            f.name for f in self._models_dir.iterdir()
            if f.suffix.lower() == ".gguf" and f.is_file()
        ]

    async def get_model_info(self, model: str) -> dict:
        path = self._models_dir / model
        if not path.exists():
            return {"name": model}
        return {
            "name": model,
            "size_bytes": path.stat().st_size,
            "provider": "llamacpp",
        }

    async def stop_generation(self, model: str) -> None:
        pass

    def provider_name(self) -> str:
        return "llamacpp"

    def stop_all(self) -> None:
        for name, proc in self._processes.items():
            if proc.poll() is None:
                proc.terminate()
                log.info("Stopped llama-server for %s", name)
        self._processes.clear()
