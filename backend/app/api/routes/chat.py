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

AGENT_SYSTEM_ADDENDUM = """

## AGENT MODE — ACTIVE TOOLS

You are now in AGENT mode. You can DIRECTLY create, update, and manage tasks.

When the user asks you to create a task, reminder, or calendar event, output a structured command block:

```task
ACTION: create
TITLE: <task title>
DESCRIPTION: <description>
DUE: <YYYY-MM-DD HH:MM> (optional)
REMINDER: <YYYY-MM-DDTHH:MM> (optional, ISO format)
PRIORITY: <low|medium|high> (default: medium)
TAGS: <comma-separated tags> (optional)
```

When updating a task:
```task
ACTION: update
ID: <task_id>
STATUS: <pending|in_progress|completed>
```

When deleting a task:
```task
ACTION: delete
ID: <task_id>
```

Always confirm the action with the user after executing it.
You have full access to the user's task list (shown below).
"""


async def _build_agent_context(app, user_id: str) -> str:
    parts = [AGENT_SYSTEM_ADDENDUM]
    task_repo = getattr(app.state, "task_repo", None)
    if task_repo:
        try:
            tasks, _ = await task_repo.list_tasks(user_id, limit=20)
            if tasks:
                parts.append("\n### Current Tasks:\n")
                for t in tasks:
                    due = t.get("due_date", "")
                    reminder = t.get("reminder_at", "")
                    parts.append(
                        f"- [{t.get('status', 'pending')}] {t.get('title', '')} "
                        f"(id: {t.get('id', '')}, priority: {t.get('priority', 'medium')}"
                        f"{f', due: {due}' if due else ''}"
                        f"{f', reminder: {reminder}' if reminder else ''})"
                    )
            else:
                parts.append("\n### Current Tasks: None\n")
        except Exception:
            parts.append("\n### Current Tasks: (unavailable)\n")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    parts.append(f"\nCurrent time: {now}\n")
    return "\n".join(parts)


async def _process_agent_response(app, user_id: str, response: str) -> None:
    import re
    task_repo = getattr(app.state, "task_repo", None)
    if not task_repo:
        return

    pattern = r"```task\s*\n(.*?)```"
    for match in re.finditer(pattern, response, re.DOTALL):
        block = match.group(1)
        fields: dict[str, str] = {}
        for line in block.strip().splitlines():
            if ":" in line:
                key, _, val = line.partition(":")
                fields[key.strip().upper()] = val.strip()

        action = fields.get("ACTION", "").lower()
        try:
            if action == "create":
                title = fields.get("TITLE", "Untitled Task")
                due_raw = fields.get("DUE", "")
                due_date = due_raw.split(" ")[0] if due_raw else None
                due_time = due_raw.split(" ")[1] if due_raw and " " in due_raw else None
                reminder = fields.get("REMINDER", "") or None
                tags_str = fields.get("TAGS", "")
                tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

                await task_repo.create(
                    user_id=user_id,
                    title=title,
                    description=fields.get("DESCRIPTION", ""),
                    due_date=due_date,
                    due_time=due_time,
                    reminder_at=reminder,
                    priority=fields.get("PRIORITY", "medium"),
                    tags=tags,
                )
                log.info("Agent created task: %s", title,
                         extra={"component": "agent", "event": "task_created"})

            elif action == "update" and fields.get("ID"):
                updates = {}
                if "STATUS" in fields:
                    updates["status"] = fields["STATUS"]
                if "TITLE" in fields:
                    updates["title"] = fields["TITLE"]
                if updates:
                    await task_repo.update(fields["ID"], user_id, updates)

            elif action == "delete" and fields.get("ID"):
                await task_repo.delete(fields["ID"], user_id)
        except Exception as e:
            log.warning("Agent task action failed: %s", e,
                        extra={"component": "agent", "event": "task_action_error"})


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

    if mode == "agent":
        agent_context = await _build_agent_context(app, user["uid"])
        system_prompt += agent_context

    history = await app.state.chat_repo.get_messages(chat_id, user["uid"], limit=50)
    messages = []
    if system_prompt:
        messages.append(ChatMessage(role="system", content=system_prompt))
    if skill_context:
        messages.append(ChatMessage(role="system", content=skill_context))
    for msg in history:
        messages.append(ChatMessage(role=msg["role"], content=msg["content"]))

    await registry.mark_busy(model_name, pc_name, user["uid"])

    perf = getattr(registry, "_perf_settings", {})
    gen_opts = GenerationOptions(
        num_ctx=perf.get("num_ctx", 4096),
        num_gpu=perf.get("num_gpu", -1),
        use_flash_attention=perf.get("flash_attn", True),
        max_tokens=perf.get("num_predict", 4096),
        temperature=perf.get("temperature", 0.7),
        top_p=perf.get("top_p", 0.9),
    )

    async def stream_response():
        full_response = ""
        final_usage = None
        try:
            async for chunk in provider.generate_stream(model_name, messages, gen_opts):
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

                activity = getattr(app.state, "activity_log", None)
                if activity:
                    await activity.record_event(user["uid"], "chat_message", {
                        "chat_id": chat_id,
                        "mode": mode,
                        "model": model_name,
                        "pc_name": pc_name,
                        "prompt_tokens": (final_usage or {}).get("prompt_tokens", 0),
                        "completion_tokens": (final_usage or {}).get("completion_tokens", 0),
                        "tokens_per_second": (final_usage or {}).get("tokens_per_second", 0),
                        "total_time_ms": (final_usage or {}).get("total_time_ms", 0),
                        "first_token_ms": (final_usage or {}).get("first_token_ms", 0),
                        "duration_ms": (final_usage or {}).get("total_time_ms", 0),
                    })

                if mode == "agent":
                    await _process_agent_response(app, user["uid"], full_response)

                extractor = getattr(app.state, "fact_extractor", None)
                if extractor:
                    recent = await app.state.chat_repo.get_messages(chat_id, user["uid"], limit=10)
                    await extractor.enqueue(user["uid"], chat_id, recent)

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


async def _chats_collection(request: Request):
    if request.method == "POST":
        return await create_chat(request)
    return await list_chats(request)


async def _chats_item(request: Request):
    if request.method == "PUT":
        return await update_chat(request)
    if request.method == "DELETE":
        return await delete_chat(request)
    return await get_chat(request)


routes = [
    Route("/api/chats", _chats_collection, methods=["GET", "POST"]),
    Route("/api/chats/{chat_id}", _chats_item, methods=["GET", "PUT", "DELETE"]),
    Route("/api/chats/{chat_id}/messages", get_messages),
    Route("/api/chat/send", send_message, methods=["POST"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/rate", rate_message, methods=["POST"]),
]
