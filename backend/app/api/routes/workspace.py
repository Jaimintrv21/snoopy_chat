from __future__ import annotations

import json
import logging
from dataclasses import asdict

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_auth, require_admin
from ...domain.interfaces.workspace import CommandRequest

log = logging.getLogger(__name__)


async def set_directory(request: Request) -> JSONResponse:
    user = await require_auth(request)
    body = await request.json()
    path = body.get("path", "")

    if not path:
        return JSONResponse({"error": "Path is required"}, status_code=400)

    workspace = request.app.state.workspace
    allowed = await workspace.set_directory(path, user["user_id"])
    if not allowed:
        return JSONResponse(
            {"error": "Directory not found or not permitted"},
            status_code=403,
        )

    count = await workspace.index()
    return JSONResponse({"ok": True, "indexed_files": count})


async def index_workspace(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    incremental = request.query_params.get("incremental", "false") == "true"
    count = await workspace.index(incremental=incremental)
    return JSONResponse({"ok": True, "indexed_files": count})


async def list_dir(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    path = request.query_params.get("path", "")
    entries = await workspace.list_dir(path)
    return JSONResponse({"entries": [asdict(e) for e in entries]})


async def read_file(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    path = request.query_params.get("path", "")
    max_lines = int(request.query_params.get("max_lines", "500"))

    if not path:
        return JSONResponse({"error": "Path is required"}, status_code=400)

    try:
        content = await workspace.read_file(path, max_lines)
        return JSONResponse({"path": path, "content": content})
    except FileNotFoundError:
        return JSONResponse({"error": "File not found"}, status_code=404)
    except PermissionError as e:
        return JSONResponse({"error": str(e)}, status_code=403)


async def search_text(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    query = request.query_params.get("query", "")
    file_glob = request.query_params.get("glob", "*")

    if not query:
        return JSONResponse({"error": "Query is required"}, status_code=400)

    results = await workspace.search_text(query, file_glob)
    return JSONResponse({"results": [asdict(r) for r in results]})


async def find_symbol(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    name = request.query_params.get("name", "")

    if not name:
        return JSONResponse({"error": "Name is required"}, status_code=400)

    symbols = await workspace.find_symbol(name)
    return JSONResponse({"symbols": [asdict(s) for s in symbols]})


async def git_status(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    status = await workspace.git_status()
    return JSONResponse({"status": status})


async def git_diff(request: Request) -> JSONResponse:
    await require_auth(request)
    workspace = request.app.state.workspace
    diff = await workspace.git_diff()
    return JSONResponse({"diff": diff})


async def set_allowed_dirs(request: Request) -> JSONResponse:
    await require_admin(request)
    body = await request.json()
    user_id = body.get("user_id", "")
    dirs = body.get("dirs", [])

    if not user_id:
        return JSONResponse({"error": "user_id is required"}, status_code=400)

    workspace = request.app.state.workspace
    workspace.set_allowed_dirs(user_id, set(dirs))
    return JSONResponse({"ok": True})


routes = [
    Route("/api/workspace/directory", set_directory, methods=["POST"]),
    Route("/api/workspace/index", index_workspace, methods=["POST"]),
    Route("/api/workspace/files", list_dir, methods=["GET"]),
    Route("/api/workspace/file", read_file, methods=["GET"]),
    Route("/api/workspace/search", search_text, methods=["GET"]),
    Route("/api/workspace/symbols", find_symbol, methods=["GET"]),
    Route("/api/workspace/git/status", git_status, methods=["GET"]),
    Route("/api/workspace/git/diff", git_diff, methods=["GET"]),
    Route("/api/workspace/permissions", set_allowed_dirs, methods=["POST"]),
]
