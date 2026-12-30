from __future__ import annotations

import logging

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_auth, require_admin
from ...skills.validator import validate_zip, validate_folder
from ...skills.loader import parse_slash_command, load_skill_for_command, get_autocomplete_skills

log = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 10 * 1024 * 1024


def _get_skill_store(request: Request):
    store = getattr(request.app.state, "skill_store", None)
    if not store:
        raise RuntimeError("Skill store not available")
    return store


async def upload_skill(request: Request) -> JSONResponse:
    user = await require_auth(request)
    skill_store = _get_skill_store(request)

    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        if not upload:
            return JSONResponse({"error": "No file uploaded"}, status_code=400)

        data = await upload.read()
        if len(data) > MAX_UPLOAD_SIZE:
            return JSONResponse({"error": f"File too large (max {MAX_UPLOAD_SIZE // 1024 // 1024} MB)"}, status_code=400)

        import zipfile, io
        if zipfile.is_zipfile(io.BytesIO(data)):
            result = validate_zip(data)
        else:
            try:
                text = data.decode("utf-8")
                if text.strip().startswith("---"):
                    result = validate_folder({"SKILL.md": text})
                else:
                    return JSONResponse({"error": "File must be a .zip archive or a SKILL.md text file starting with --- frontmatter"}, status_code=400)
            except UnicodeDecodeError:
                return JSONResponse({"error": "File is not a valid zip archive or text file"}, status_code=400)

    elif "application/json" in content_type:
        body = await request.json()
        files = body.get("files", {})
        if not files:
            return JSONResponse({"error": "No files provided"}, status_code=400)
        result = validate_folder(files)

    else:
        return JSONResponse({"error": "Upload a .zip file or send JSON with files"}, status_code=400)

    if not result.valid:
        return JSONResponse({
            "error": "Validation failed",
            "errors": result.errors,
            "warnings": result.warnings,
        }, status_code=400)

    existing = await skill_store.get_skill_by_name(result.name)
    if existing:
        return JSONResponse({
            "error": f"Skill '{result.name}' already exists. Delete it first to re-upload.",
        }, status_code=409)

    fm = result.frontmatter
    skill_id = await skill_store.save_skill({
        "name": result.name,
        "description": result.description,
        "version": fm.version if fm else "1.0",
        "author": fm.author if fm else "",
        "system_prompt": result.system_prompt,
        "tools_required": fm.tools if fm else [],
        "needs_internet": fm.needs_internet if fm else False,
        "files": result.files,
        "uploaded_by": user["user_id"],
    })

    response = {"ok": True, "id": skill_id, "name": result.name}
    if result.warnings:
        response["warnings"] = result.warnings
    return JSONResponse(response)


async def list_skills(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    status = request.query_params.get("status", "")
    skills = await skill_store.list_skills(status=status)
    return JSONResponse({
        "skills": [
            {
                "id": s["id"],
                "name": s["name"],
                "description": s["description"],
                "version": s["version"],
                "author": s["author"],
                "status": s["status"],
                "needs_internet": s["needs_internet"],
                "tools_required": s["tools_required"],
                "created_at": s["created_at"],
            }
            for s in skills
        ]
    })


async def get_skill(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    skill_id = request.path_params["skill_id"]
    skill = await skill_store.get_skill(skill_id)
    if not skill:
        return JSONResponse({"error": "Skill not found"}, status_code=404)
    return JSONResponse(skill)


async def enable_skill(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    skill_id = request.path_params["skill_id"]
    success = await skill_store.enable_skill(skill_id)
    if not success:
        return JSONResponse({"error": "Skill not found"}, status_code=404)
    return JSONResponse({"ok": True})


async def disable_skill(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    skill_id = request.path_params["skill_id"]
    success = await skill_store.disable_skill(skill_id)
    if not success:
        return JSONResponse({"error": "Skill not found"}, status_code=404)
    return JSONResponse({"ok": True})


async def delete_skill(request: Request) -> JSONResponse:
    await require_admin(request)
    skill_store = _get_skill_store(request)
    skill_id = request.path_params["skill_id"]
    success = await skill_store.delete_skill(skill_id)
    if not success:
        return JSONResponse({"error": "Skill not found"}, status_code=404)
    return JSONResponse({"ok": True})


async def seed_skills(request: Request) -> JSONResponse:
    """Seed skills from .skill files in a directory."""
    await require_admin(request)
    skill_store = _get_skill_store(request)

    import os
    from pathlib import Path

    skills_dir = os.environ.get("SKILLS_DIR", r"C:\SKILLS-AI")
    p = Path(skills_dir)
    if not p.exists():
        return JSONResponse({"error": f"Skills directory not found: {skills_dir}"}, status_code=404)

    files = list(p.glob("*.skill"))
    imported = []
    skipped = []

    for f in files:
        data = f.read_bytes()
        result = validate_zip(data)
        if not result.valid:
            skipped.append({"file": f.name, "errors": result.errors})
            continue

        existing = await skill_store.get_skill_by_name(result.name)
        if existing:
            skipped.append({"file": f.name, "reason": "already exists"})
            continue

        fm = result.frontmatter
        await skill_store.save_skill({
            "name": result.name,
            "description": result.description,
            "version": fm.version if fm else "1.0",
            "author": fm.author if fm else "",
            "system_prompt": result.system_prompt,
            "tools_required": fm.tools if fm else [],
            "needs_internet": fm.needs_internet if fm else False,
            "files": result.files,
            "uploaded_by": "system",
        })
        imported.append(result.name)

    return JSONResponse({"imported": imported, "skipped": skipped})


async def autocomplete(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    prefix = request.query_params.get("prefix", "")
    suggestions = await get_autocomplete_skills(skill_store, prefix)
    return JSONResponse({"suggestions": suggestions})


async def resolve_command(request: Request) -> JSONResponse:
    await require_auth(request)
    skill_store = _get_skill_store(request)
    body = await request.json()
    text = body.get("text", "")

    parsed = parse_slash_command(text)
    if not parsed:
        return JSONResponse({"error": "Not a valid slash command"}, status_code=400)

    name, user_input = parsed
    skill = await load_skill_for_command(skill_store, name)
    if not skill:
        return JSONResponse({"error": f"Skill '{name}' not found or disabled"}, status_code=404)

    from ...skills.loader import build_skill_context
    context = build_skill_context(skill, user_input)

    return JSONResponse({
        "skill_name": skill["name"],
        "system_prompt": context,
        "needs_internet": skill.get("needs_internet", False),
        "tools_required": skill.get("tools_required", []),
    })


routes = [
    Route("/api/skills", list_skills, methods=["GET"]),
    Route("/api/skills/upload", upload_skill, methods=["POST"]),
    Route("/api/skills/seed", seed_skills, methods=["POST"]),
    Route("/api/skills/autocomplete", autocomplete, methods=["GET"]),
    Route("/api/skills/command", resolve_command, methods=["POST"]),
    Route("/api/skills/{skill_id}", get_skill, methods=["GET"]),
    Route("/api/skills/{skill_id}/enable", enable_skill, methods=["POST"]),
    Route("/api/skills/{skill_id}/disable", disable_skill, methods=["POST"]),
    Route("/api/skills/{skill_id}", delete_skill, methods=["DELETE"]),
]
