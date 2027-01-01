from __future__ import annotations

import logging
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_auth

log = logging.getLogger(__name__)


def _get_memory_store(request: Request):
    store = getattr(request.app.state, "memory_store", None)
    if not store:
        return None
    return store


def _get_retriever(request: Request):
    return getattr(request.app.state, "memory_retriever", None)


@require_auth
async def memory_status(request: Request) -> JSONResponse:
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"available": False, "reason": "Neo4j not configured"})
    available = await store.is_available()
    return JSONResponse({"available": available})


async def search_memories(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"memories": [], "available": False})

    query = request.query_params.get("q", "")
    limit = int(request.query_params.get("limit", "10"))
    if not query:
        return JSONResponse({"error": "Query parameter 'q' is required"}, status_code=400)

    results = await store.search(user["user_id"], query, limit=limit)
    return JSONResponse({"memories": results})


async def get_memory(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    memory_id = request.path_params["memory_id"]
    mem = await store.get_memory(memory_id, user["user_id"])
    if not mem:
        return JSONResponse({"error": "Memory not found"}, status_code=404)
    return JSONResponse(mem)


async def create_memory(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    body = await request.json()
    content = body.get("content", "")
    if not content:
        return JSONResponse({"error": "Content is required"}, status_code=400)

    memory_id = await store.store_memory(
        user_id=user["user_id"],
        content=content,
        source_chat_id=body.get("source_chat_id", ""),
    )
    return JSONResponse({"id": memory_id, "ok": True})


async def update_memory(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    memory_id = request.path_params["memory_id"]
    body = await request.json()
    content = body.get("content", "")
    if not content:
        return JSONResponse({"error": "Content is required"}, status_code=400)

    success = await store.update_memory(memory_id, user["user_id"], content)
    if not success:
        return JSONResponse({"error": "Memory not found"}, status_code=404)
    return JSONResponse({"ok": True})


async def delete_memory(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    memory_id = request.path_params["memory_id"]
    success = await store.delete_memory(memory_id, user["user_id"])
    if not success:
        return JSONResponse({"error": "Memory not found"}, status_code=404)
    return JSONResponse({"ok": True})


async def get_context(request: Request) -> JSONResponse:
    user = await require_auth(request)
    retriever = _get_retriever(request)
    if not retriever:
        return JSONResponse({"memories": [], "chat_summaries": [], "token_count": 0})

    query = request.query_params.get("q", "")
    chat_id = request.query_params.get("chat_id", "")
    project_id = request.query_params.get("project_id", "")

    if not query:
        return JSONResponse({"error": "Query parameter 'q' is required"}, status_code=400)

    context = await retriever.build_context(
        user_id=user["user_id"],
        query=query,
        chat_id=chat_id,
        project_id=project_id,
    )
    return JSONResponse(retriever.to_dict(context))


async def export_memories(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    data = await store.export_user_memories(user["user_id"])
    return JSONResponse(data)


async def import_memories(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    body = await request.json()
    data = body.get("data")
    mode = body.get("mode", "merge")

    if not data:
        return JSONResponse({"error": "Export data is required"}, status_code=400)
    if mode not in ("merge", "replace"):
        return JSONResponse({"error": "Mode must be 'merge' or 'replace'"}, status_code=400)

    if data.get("version") != "1.0":
        return JSONResponse({"error": "Unsupported export version"}, status_code=400)

    preview = {
        "memories": len(data.get("memories", [])),
        "entities": len(data.get("entities", [])),
        "relationships": len(data.get("relationships", [])),
        "chat_summaries": len(data.get("chat_summaries", [])),
        "mode": mode,
    }

    if not body.get("confirm"):
        return JSONResponse({"preview": preview, "confirm_required": True})

    stats = await store.import_user_memories(user["user_id"], data, mode=mode)
    if "error" in stats:
        return JSONResponse({"error": stats["error"]}, status_code=400)
    return JSONResponse({"ok": True, "stats": stats})


async def rebuild_graph(request: Request) -> JSONResponse:
    user = await require_auth(request)
    store = _get_memory_store(request)
    if not store:
        return JSONResponse({"error": "Memory not available"}, status_code=503)

    count = await store.rebuild_graph(user["user_id"])
    return JSONResponse({"ok": True, "nodes_rebuilt": count})


async def sync_memories(request: Request) -> JSONResponse:
    from ..middleware.auth import require_admin as _ra
    user = await _ra(request)

    extractor = getattr(request.app.state, "fact_extractor", None)
    chat_repo = getattr(request.app.state, "chat_repo", None)
    if not extractor or not chat_repo:
        return JSONResponse({"error": "Memory extraction not available"}, status_code=503)

    db = request.app.state.db
    chats_cursor = db.db.chats.find({}).limit(200)
    queued = 0
    async for chat_doc in chats_cursor:
        chat_id = str(chat_doc.get("_id", ""))
        uid = chat_doc.get("user_id", "")
        if not chat_id or not uid:
            continue
        messages = await chat_repo.get_messages(chat_id, uid, limit=20)
        if messages:
            await extractor.enqueue(uid, chat_id, messages)
            queued += 1

    return JSONResponse({"ok": True, "chats_queued": queued})


async def _memory_collection(request: Request):
    if request.method == "POST":
        return await create_memory(request)
    return JSONResponse({"error": "Method not allowed"}, status_code=405)


async def _memory_item(request: Request):
    if request.method == "PUT":
        return await update_memory(request)
    if request.method == "DELETE":
        return await delete_memory(request)
    return await get_memory(request)


routes = [
    Route("/api/memory/status", memory_status, methods=["GET"]),
    Route("/api/memory/search", search_memories, methods=["GET"]),
    Route("/api/memory/context", get_context, methods=["GET"]),
    Route("/api/memory/export", export_memories, methods=["GET"]),
    Route("/api/memory/import", import_memories, methods=["POST"]),
    Route("/api/memory/rebuild", rebuild_graph, methods=["POST"]),
    Route("/api/memory/sync", sync_memories, methods=["POST"]),
    Route("/api/memory/{memory_id}", _memory_item, methods=["GET", "PUT", "DELETE"]),
    Route("/api/memory", _memory_collection, methods=["POST"]),
]
