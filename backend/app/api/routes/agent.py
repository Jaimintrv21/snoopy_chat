from __future__ import annotations

import json
import logging
from dataclasses import asdict

from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from ..middleware.auth import require_auth
from ...agent.loop import AgentLoop, AgentTask, TaskStatus, stream_agent_steps
from ...domain.interfaces.workspace import AgentStepType

log = logging.getLogger(__name__)


def _get_agent_loop(request: Request) -> AgentLoop:
    loop = getattr(request.app.state, "agent_loop", None)
    if not loop:
        raise RuntimeError("Agent loop not initialized")
    return loop


def _serialize_step(step) -> dict:
    return {
        "step_type": step.step_type.value,
        "content": step.content,
        "tool_name": step.tool_name,
        "tool_args": step.tool_args,
        "tool_result": step.tool_result,
        "status": step.status.value,
        "requires_approval": step.requires_approval,
    }


def _serialize_task(task: AgentTask) -> dict:
    return {
        "task_id": task.task_id,
        "status": task.status.value,
        "prompt": task.prompt,
        "plan": task.plan,
        "steps": [_serialize_step(s) for s in task.steps],
        "files_modified": task.files_modified,
        "created_at": task.created_at,
    }


async def start_task(request: Request) -> JSONResponse:
    user = await require_auth(request)
    body = await request.json()
    prompt = body.get("prompt", "")

    if not prompt:
        return JSONResponse({"error": "Prompt is required"}, status_code=400)

    workspace = request.app.state.workspace
    if not workspace._root:
        return JSONResponse(
            {"error": "No workspace directory set. Set one first at /api/workspace/directory"},
            status_code=400,
        )

    workspace._task_repo = getattr(request.app.state, "task_repo", None)
    workspace._user_id = user.get("uid", user.get("user_id", ""))

    loop = _get_agent_loop(request)
    uid = user.get("uid", user.get("user_id", ""))
    task = await loop.start_task(
        user_id=uid,
        chat_id=body.get("chat_id", ""),
        prompt=prompt,
    )

    return JSONResponse(_serialize_task(task))


async def stream_task(request: Request) -> StreamingResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    async def event_stream():
        async for step in stream_agent_steps(loop, task):
            data = json.dumps(_serialize_step(step))
            yield f"event: step\ndata: {data}\n\n"

        yield f"event: done\ndata: {json.dumps({'status': task.status.value})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


async def get_task(request: Request) -> JSONResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    return JSONResponse(_serialize_task(task))


async def list_tasks(request: Request) -> JSONResponse:
    user = await require_auth(request)
    loop = _get_agent_loop(request)
    tasks = loop.list_tasks(user.get("uid", user.get("user_id", "")))
    return JSONResponse({"tasks": [_serialize_task(t) for t in tasks]})


async def approve_step(request: Request) -> JSONResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    body = await request.json()
    step_index = body.get("step_index")

    if step_index is None:
        return JSONResponse({"error": "step_index is required"}, status_code=400)

    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    result_step = await loop.approve_step(task, step_index)
    return JSONResponse(_serialize_step(result_step))


async def reject_step(request: Request) -> JSONResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    body = await request.json()
    step_index = body.get("step_index")

    if step_index is None:
        return JSONResponse({"error": "step_index is required"}, status_code=400)

    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    result_step = await loop.reject_step(task, step_index)
    return JSONResponse(_serialize_step(result_step))


async def cancel_task(request: Request) -> JSONResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    await loop.cancel_task(task_id)
    return JSONResponse({"ok": True})


async def undo_task(request: Request) -> JSONResponse:
    user = await require_auth(request)
    task_id = request.path_params["task_id"]
    loop = _get_agent_loop(request)
    task = loop.get_task(task_id)

    if not task:
        return JSONResponse({"error": "Task not found"}, status_code=404)
    if task.user_id != user.get("uid", user.get("user_id", "")):
        return JSONResponse({"error": "Not your task"}, status_code=403)

    success = await loop.undo_task(task_id)
    if not success:
        return JSONResponse({"error": "No backup available for this task"}, status_code=400)
    return JSONResponse({"ok": True, "files_restored": task.files_modified})


routes = [
    Route("/api/agent/task", start_task, methods=["POST"]),
    Route("/api/agent/task/{task_id}", get_task, methods=["GET"]),
    Route("/api/agent/task/{task_id}/stream", stream_task, methods=["GET"]),
    Route("/api/agent/tasks", list_tasks, methods=["GET"]),
    Route("/api/agent/task/{task_id}/approve", approve_step, methods=["POST"]),
    Route("/api/agent/task/{task_id}/reject", reject_step, methods=["POST"]),
    Route("/api/agent/task/{task_id}/cancel", cancel_task, methods=["POST"]),
    Route("/api/agent/task/{task_id}/undo", undo_task, methods=["POST"]),
]
