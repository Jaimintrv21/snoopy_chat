from __future__ import annotations

import io
import json
import logging
import zipfile
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)

MAX_IMPORT_SIZE = 100 * 1024 * 1024  # 100 MB


async def create_backup(request: Request) -> Response:
    await require_admin(request)

    db = request.app.state.mongo
    now = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        collections = ["users", "chats", "messages", "settings", "skills"]
        for col_name in collections:
            col = db.db[col_name]
            docs = []
            async for doc in col.find():
                doc["_id"] = str(doc["_id"]) if "_id" in doc else ""
                docs.append(doc)
            zf.writestr(
                f"{col_name}.json",
                json.dumps(docs, default=str, ensure_ascii=False),
            )

        neo4j_store = getattr(request.app.state, "memory_store", None)
        if neo4j_store and hasattr(neo4j_store, "export_all"):
            try:
                memory_data = await neo4j_store.export_all()
                zf.writestr("neo4j_memory.json", json.dumps(memory_data, default=str))
            except Exception as e:
                log.warning("Could not export Neo4j data: %s", e)

        manifest = {
            "version": "1.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "collections": collections,
            "has_neo4j": neo4j_store is not None,
        }
        zf.writestr("manifest.json", json.dumps(manifest))

    data = buf.getvalue()
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="snoopy_backup_{now}.zip"',
            "Content-Length": str(len(data)),
        },
    )


async def restore_backup(request: Request) -> JSONResponse:
    await require_admin(request)

    form = await request.form()
    upload = form.get("file")
    if not upload:
        return JSONResponse({"error": "No file uploaded"}, status_code=400)

    data = await upload.read()
    if len(data) > MAX_IMPORT_SIZE:
        return JSONResponse({"error": "Backup file too large"}, status_code=400)

    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return JSONResponse({"error": "Invalid zip file"}, status_code=400)

    if "manifest.json" not in zf.namelist():
        return JSONResponse({"error": "Missing manifest.json — not a valid backup"}, status_code=400)

    manifest = json.loads(zf.read("manifest.json"))
    version = manifest.get("version", "")
    if version != "1.0":
        return JSONResponse({"error": f"Unsupported backup version: {version}"}, status_code=400)

    body = await request.json() if request.headers.get("x-confirm") == "true" else {}
    if body.get("confirm") is not True and request.headers.get("x-confirm") != "true":
        collections = manifest.get("collections", [])
        counts: dict[str, int] = {}
        for col_name in collections:
            fname = f"{col_name}.json"
            if fname in zf.namelist():
                docs = json.loads(zf.read(fname))
                counts[col_name] = len(docs)
        return JSONResponse({
            "preview": True,
            "version": version,
            "created_at": manifest.get("created_at", ""),
            "collections": counts,
            "has_neo4j": manifest.get("has_neo4j", False),
        })

    db = request.app.state.mongo
    restored: dict[str, int] = {}

    for col_name in manifest.get("collections", []):
        fname = f"{col_name}.json"
        if fname not in zf.namelist():
            continue

        docs = json.loads(zf.read(fname))
        if not docs:
            continue

        col = db.db[col_name]
        await col.delete_many({})
        for doc in docs:
            if "_id" in doc and doc["_id"]:
                doc["_id"] = doc["_id"]
            await col.insert_one(doc)
        restored[col_name] = len(docs)

    neo4j_restored = False
    if manifest.get("has_neo4j") and "neo4j_memory.json" in zf.namelist():
        neo4j_store = getattr(request.app.state, "memory_store", None)
        if neo4j_store and hasattr(neo4j_store, "import_all"):
            try:
                memory_data = json.loads(zf.read("neo4j_memory.json"))
                await neo4j_store.import_all(memory_data)
                neo4j_restored = True
            except Exception as e:
                log.warning("Could not restore Neo4j data: %s", e)

    zf.close()
    return JSONResponse({
        "ok": True,
        "restored": restored,
        "neo4j_restored": neo4j_restored,
    })


async def backup_status(request: Request) -> JSONResponse:
    await require_admin(request)
    db = request.app.state.mongo
    neo4j = getattr(request.app.state, "memory_store", None)

    counts: dict[str, int] = {}
    for col_name in ["users", "chats", "messages", "settings", "skills"]:
        col = db.db[col_name]
        counts[col_name] = await col.count_documents({})

    return JSONResponse({
        "collections": counts,
        "neo4j_available": neo4j is not None,
    })


routes = [
    Route("/api/admin/backup", create_backup, methods=["GET"]),
    Route("/api/admin/backup/restore", restore_backup, methods=["POST"]),
    Route("/api/admin/backup/status", backup_status, methods=["GET"]),
]
