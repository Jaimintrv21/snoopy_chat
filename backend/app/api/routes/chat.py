from __future__ import annotations

import json
import logging
import asyncio
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from ..middleware.auth import require_auth
from ...domain.interfaces.llm_provider import ChatMessage, GenerationOptions

log = logging.getLogger(__name__)


@require_auth
async def create_chat(request: Request) -> JSONResponse:
    user = request.state.user
    body = await request.json()
    title = body.get("title", "New chat")
    mode = body.get("mode", "chat")
    project_id = body.get("project_id", "")

    chat = await request.app.state.chat_repo.create_chat(
        user["uid"], title, mode, project_id
    )
    return JSONResponse(chat, status_code=201)


@require_auth
async def list_chats(request: Request) -> JSONResponse:
    user = request.state.user
    project_id = request.query_params.get("project_id", "")
    skip = int(request.query_params.get("skip", "0"))
    limit = int(request.query_params.get("limit", "50"))
    chats = await request.app.state.chat_repo.list_chats(
        user["uid"], project_id, skip, limit
    )
    return JSONResponse({"chats": chats})


@require_auth
async def get_chat(request: Request) -> JSONResponse:
    user = request.state.user
    chat_id = request.path_params["chat_id"]
    chat = await request.app.state.chat_repo.get_chat(chat_id, user["uid"])
    if not chat:
        return JSONResponse({"error": "Chat not found"}, status_code=404)
    return JSONResponse(chat)


@require_auth
async def update_chat(request: Request) -> JSONResponse:
    user = request.state.user
    chat_id = request.path_params["chat_id"]
    body = await request.json()
    allowed = {"title", "pinned", "mode", "model", "project_id"}
    updates = {k: v for k, v in body.items() if k in allowed}
    ok = await request.app.state.chat_repo.update_chat(chat_id, user["uid"], **updates)
    return JSONResponse({"ok": ok})


@require_auth
async def delete_chat(request: Request) -> JSONResponse:
    user = request.state.user
    chat_id = request.path_params["chat_id"]
    ok = await request.app.state.chat_repo.delete_chat(chat_id, user["uid"])
    return JSONResponse({"ok": ok})


@require_auth
async def get_messages(request: Request) -> JSONResponse:
    user = request.state.user
    chat_id = request.path_params["chat_id"]
    skip = int(request.query_params.get("skip", "0"))
    limit = int(request.query_params.get("limit", "100"))
    msgs = await request.app.state.chat_repo.get_messages(chat_id, user["uid"], skip, limit)
    return JSONResponse({"messages": msgs})


@require_auth
async def send_message(request: Request) -> StreamingResponse:
    user = request.state.user
    body = await request.json()
    chat_id = body.get("chat_id", "")
    content = body.get("content", "")
    mode = body.get("mode", "chat")
    model_name = body.get("model", "")
    skill_context = body.get("skill_context", "")

    if not content.strip():
        return JSONResponse({"error": "Empty message"}, status_code=400)

    app = request.app
    registry = app.state.model_registry

    if not model_name:
        from ...domain.interfaces import ModelCategory
        cat = ModelCategory.CODING if mode == "code" else ModelCategory.CHAT
        available = await registry.get_available_models(cat)
        available = [m for m in available if m.has_capacity]
        if not available:
            return JSONResponse({
                "error": f"No {cat.value} models available right now. Check the status pill for model availability."
            }, status_code=503)
        model_name = available[0].name
        pc_name = available[0].pc_name
    else:
        model_info = None
        for m in (await registry.get_status()).get("chat", {}).get("available", []):
            if m == model_name:
                model_info = await registry.get_model(model_name)
                break
        if not model_info:
            for m in (await registry.get_status()).get("coding", {}).get("available", []):
                if m == model_name:
                    model_info = await registry.get_model(model_name)
                    break
        pc_name = model_info.pc_name if model_info else "main"

    provider = registry.get_provider(model_name, pc_name)
    if not provider:
        return JSONResponse({"error": f"Model '{model_name}' not found"}, status_code=404)

    user_msg = await app.state.chat_repo.add_message(chat_id, user["uid"], {
        "role": "user",
        "content": content,
        "mode": mode,
    })

    system_prompt_path = app.state.config.root_dir / "backend" / "app" / "prompts" / "assistant.md"
    system_prompt = ""
    if system_prompt_path.exists():
        system_prompt = system_prompt_path.read_text(encoding="utf-8")

    history = await app.state.chat_repo.get_messages(chat_id, user["uid"], limit=50)
    messages = []
    if system_prompt:
        messages.append(ChatMessage(role="system", content=system_prompt))
    if skill_context:
        messages.append(ChatMessage(role="system", content=skill_context))
    for msg in history:
        messages.append(ChatMessage(role=msg["role"], content=msg["content"]))

    await registry.mark_busy(model_name, pc_name, user["uid"])

    async def stream_response():
        full_response = ""
        final_usage = None
        try:
            async for chunk in provider.generate_stream(model_name, messages):
                if chunk.text:
                    full_response += chunk.text
                    yield f"data: {json.dumps({'text': chunk.text})}\n\n"
                if chunk.tool_call:
                    yield f"data: {json.dumps({'tool_call': chunk.tool_call})}\n\n"
                if chunk.done:
                    final_usage = chunk.usage
                    yield f"data: {json.dumps({'done': True, 'usage': chunk.usage})}\n\n"
        except asyncio.CancelledError:
            yield f"data: {json.dumps({'stopped': True})}\n\n"
        finally:
            await registry.mark_free(model_name, pc_name, user["uid"])
            if full_response:
                await app.state.chat_repo.add_message(chat_id, user["uid"], {
                    "role": "assistant",
                    "content": full_response,
                    "model": model_name,
                    "pc_name": pc_name,
                    "mode": mode,
                    "usage": final_usage,
                    "generation_stats": final_usage,
                })

    return StreamingResponse(
        stream_response(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@require_auth
async def rate_message(request: Request) -> JSONResponse:
    user = request.state.user
    chat_id = request.path_params["chat_id"]
    message_id = request.path_params["message_id"]
    body = await request.json()
    rating = body.get("rating", "")
    tags = body.get("tags", [])
    correction = body.get("correction", "")

    if rating not in ("", "like", "dislike"):
        return JSONResponse({"error": "Invalid rating"}, status_code=400)

    ok = await request.app.state.chat_repo.update_message(
        chat_id, message_id, user["uid"],
        rating=rating,
        rating_tags=tags,
        rating_correction=correction,
    )

    if ok:
        await request.app.state.db.db.ratings.insert_one({
            "user_id": user["uid"],
            "chat_id": chat_id,
            "message_id": message_id,
            "rating": rating,
            "tags": tags,
            "correction": correction,
            "created_at": datetime.now(timezone.utc),
        })

    return JSONResponse({"ok": ok})


routes = [
    Route("/api/chats", create_chat, methods=["POST"]),
    Route("/api/chats", list_chats),
    Route("/api/chats/{chat_id}", get_chat),
    Route("/api/chats/{chat_id}", update_chat, methods=["PUT"]),
    Route("/api/chats/{chat_id}", delete_chat, methods=["DELETE"]),
    Route("/api/chats/{chat_id}/messages", get_messages),
    Route("/api/chat/send", send_message, methods=["POST"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/rate", rate_message, methods=["POST"]),
]
