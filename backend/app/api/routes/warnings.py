from __future__ import annotations

import logging
import shutil
from datetime import datetime, timedelta, timezone

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore[assignment]

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)

CRITICAL_DISK_GB = 2
CRITICAL_MEMORY_PERCENT = 90
QUEUE_WARNING_LENGTH = 10


@require_admin
async def system_warnings(request: Request) -> JSONResponse:
    warnings = []
    criticals = []

    try:
        disk = shutil.disk_usage("/")
        free_gb = disk.free / (1024**3)
        if free_gb < CRITICAL_DISK_GB:
            criticals.append({
                "type": "low_disk",
                "message": f"Low disk space: {free_gb:.1f} GB free",
                "severity": "critical",
            })
    except Exception:
        pass

    try:
        if psutil is None:
            raise ImportError("psutil not installed")
        mem = psutil.virtual_memory()
        if mem.percent > CRITICAL_MEMORY_PERCENT:
            criticals.append({
                "type": "low_memory",
                "message": f"High memory usage: {mem.percent:.0f}%",
                "severity": "critical",
            })
    except Exception:
        pass

    registry = getattr(request.app.state, "model_registry", None)
    if registry:
        status = await registry.get_status()
        online = sum(1 for m in status.get("models", []) if m.get("status") == "online")
        if online == 0 and status.get("models"):
            criticals.append({
                "type": "no_models",
                "message": "No models are online",
                "severity": "critical",
            })

    queue = getattr(request.app.state, "request_queue", None)
    if queue:
        pending = getattr(queue, "pending_count", 0)
        if callable(pending):
            pending = pending()
        if pending > QUEUE_WARNING_LENGTH:
            warnings.append({
                "type": "queue_long",
                "message": f"Request queue has {pending} pending items",
                "severity": "warning",
            })

    neo4j = getattr(request.app.state, "memory_store", None)
    if neo4j is None:
        warnings.append({
            "type": "neo4j_offline",
            "message": "Neo4j is not connected — memory features disabled",
            "severity": "warning",
        })

    db = request.app.state.db
    log_col = db.db["logs"]
    now = datetime.now(timezone.utc)
    hour_ago = now - timedelta(hours=1)

    recent_errors = await log_col.count_documents({
        "level": {"$in": ["Error", "error", "ERROR"]},
        "timestamp": {"$gte": hour_ago},
    })
    if recent_errors > 20:
        warnings.append({
            "type": "error_spike",
            "message": f"{recent_errors} errors in the last hour",
            "severity": "warning",
        })

    recent_critical = await log_col.count_documents({
        "level": {"$in": ["Critical", "critical", "CRITICAL"]},
        "acknowledged": {"$ne": True},
    })
    if recent_critical > 0:
        criticals.append({
            "type": "unresolved_critical",
            "message": f"{recent_critical} unresolved critical log entries",
            "severity": "critical",
        })

    model_failures = await log_col.count_documents({
        "component": "model",
        "level": {"$in": ["Error", "error", "ERROR"]},
        "timestamp": {"$gte": hour_ago},
    })
    if model_failures > 5:
        warnings.append({
            "type": "model_failures",
            "message": f"{model_failures} model failures in the last hour",
            "severity": "warning",
        })

    return JSONResponse({
        "criticals": criticals,
        "warnings": warnings,
        "checked_at": now.isoformat(),
    })


@require_admin
async def dismiss_warning(request: Request) -> JSONResponse:
    body = await request.json()
    warning_type = body.get("type", "")

    snoozed = getattr(request.app.state, "_snoozed_warnings", set())
    snoozed.add(warning_type)
    request.app.state._snoozed_warnings = snoozed

    return JSONResponse({"ok": True, "snoozed": warning_type})


routes = [
    Route("/api/admin/warnings", system_warnings),
    Route("/api/admin/warnings/dismiss", dismiss_warning, methods=["POST"]),
]
