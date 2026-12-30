from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

log = logging.getLogger(__name__)


@dataclass
class QueuedRequest:
    request_id: str
    user_id: str
    model_name: str
    pc_name: str
    category: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event: asyncio.Event = field(default_factory=asyncio.Event)
    position: int = 0
    cancelled: bool = False


class RequestQueue:
    def __init__(self, max_concurrent: int = 1):
        self._queue: list[QueuedRequest] = []
        self._active: dict[str, QueuedRequest] = {}
        self._max_concurrent = max_concurrent
        self._lock = asyncio.Lock()

    @property
    def queue_length(self) -> int:
        return len(self._queue)

    @property
    def active_count(self) -> int:
        return len(self._active)

    async def enqueue(self, request: QueuedRequest) -> int:
        async with self._lock:
            if len(self._active) < self._max_concurrent:
                self._active[request.request_id] = request
                request.event.set()
                return 0

            self._queue.append(request)
            position = len(self._queue)
            request.position = position
            self._update_positions()
            return position

    async def wait_for_turn(self, request: QueuedRequest, timeout: float = 300) -> bool:
        try:
            await asyncio.wait_for(request.event.wait(), timeout=timeout)
            return not request.cancelled
        except asyncio.TimeoutError:
            await self.cancel(request.request_id)
            return False

    async def complete(self, request_id: str) -> None:
        async with self._lock:
            self._active.pop(request_id, None)
            self._promote_next()

    async def cancel(self, request_id: str) -> None:
        async with self._lock:
            if request_id in self._active:
                self._active.pop(request_id)
                self._promote_next()
                return

            self._queue = [r for r in self._queue if r.request_id != request_id]
            self._update_positions()

    def _promote_next(self) -> None:
        while self._queue and len(self._active) < self._max_concurrent:
            next_req = self._queue.pop(0)
            if not next_req.cancelled:
                self._active[next_req.request_id] = next_req
                next_req.event.set()
                log.info("Promoted request %s", next_req.request_id,
                         extra={"component": "queue", "event": "promote"})
        self._update_positions()

    def _update_positions(self) -> None:
        for i, req in enumerate(self._queue):
            req.position = i + 1

    def get_status(self) -> dict:
        return {
            "active": len(self._active),
            "queued": len(self._queue),
            "positions": [
                {"request_id": r.request_id, "user_id": r.user_id,
                 "model": r.model_name, "position": r.position}
                for r in self._queue
            ],
        }
