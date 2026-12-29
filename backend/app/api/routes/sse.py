from __future__ import annotations

import asyncio
import json
import logging

from starlette.requests import Request
from starlette.responses import StreamingResponse
from starlette.routing import Route

from ..middleware.auth import get_current_user

log = logging.getLogger(__name__)

_subscribers: dict[str, asyncio.Queue] = {}


def broadcast_status(data: dict) -> None:
    for uid, queue in list(_subscribers.items()):
        try:
            queue.put_nowait(data)
        except asyncio.QueueFull:
            pass


async def status_stream(request: Request) -> StreamingResponse:
    user = await get_current_user(request)
    if not user:
        from starlette.responses import Response
        return Response("Not authenticated", status_code=401)

    uid = user["uid"]
    queue: asyncio.Queue = asyncio.Queue(maxsize=50)
    _subscribers[uid] = queue

    async def event_gen():
        try:
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"data: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    yield f": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            _subscribers.pop(uid, None)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def heartbeat(request: Request) -> None:
    user = await get_current_user(request)
    if not user:
        from starlette.responses import JSONResponse
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    body = await request.json()
    session_id = body.get("session_id", "default")
    await request.app.state.activity_log.heartbeat(user["uid"], session_id)

    from starlette.responses import JSONResponse
    return JSONResponse({"ok": True})


routes = [
    Route("/api/sse/status", status_stream),
    Route("/api/heartbeat", heartbeat, methods=["POST"]),
]
