from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_auth, require_admin


@require_auth
async def list_models(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    status = await registry.get_status()
    return JSONResponse(status)


@require_auth
async def model_status(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    status = await registry.get_status()
    online = await request.app.state.activity_log.get_online_users()

    return JSONResponse({
        "models": status,
        "online_users": len(set(u["user_id"] for u in online)),
        "online_details": online if request.state.user.get("role") == "admin" else [],
    })


@require_admin
async def set_category(request: Request) -> JSONResponse:
    body = await request.json()
    model_name = body.get("model", "")
    category = body.get("category", "")
    if category not in ("chat", "coding"):
        return JSONResponse({"error": "Category must be 'chat' or 'coding'"}, status_code=400)

    from ...domain.interfaces import ModelCategory
    registry = request.app.state.model_registry
    await registry.set_model_category(model_name, ModelCategory(category))
    return JSONResponse({"ok": True})


@require_auth
async def hardware_info(request: Request) -> JSONResponse:
    hw = request.app.state.hardware_info
    from ...hardware import recommend_models
    recs = recommend_models(hw)
    return JSONResponse({
        "hardware": {
            "cpu": hw.cpu_name,
            "cores": hw.cpu_cores,
            "threads": hw.cpu_threads,
            "ram_mb": hw.ram_mb,
            "gpus": [{"name": g.name, "vram_mb": g.vram_mb, "cuda": g.cuda_available} for g in hw.gpus],
            "tier": hw.tier,
            "disk_free_mb": hw.disk_free_mb,
        },
        "recommendations": [
            {"model": r.model_name, "quant": r.quantization, "size": r.param_size,
             "category": r.category, "reason": r.reason}
            for r in recs
        ],
    })


@require_admin
async def preload_model(request: Request) -> JSONResponse:
    body = await request.json()
    model_name = body.get("model", "")
    pc_name = body.get("pc_name", "main")

    registry = request.app.state.model_registry
    provider = registry.get_provider(model_name, pc_name)
    if not provider:
        return JSONResponse({"error": f"Model '{model_name}' not found on {pc_name}"}, status_code=404)

    try:
        from ...domain.interfaces.llm_provider import ChatMessage
        messages = [ChatMessage(role="user", content="Hi")]
        async for chunk in provider.generate_stream(model_name, messages):
            if chunk.done:
                break
        return JSONResponse({"ok": True, "model": model_name, "pc": pc_name})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@require_auth
async def queue_status(request: Request) -> JSONResponse:
    queue = request.app.state.request_queue
    return JSONResponse(queue.get_status())


@require_auth
async def model_pulse(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    freed = await registry.cleanup_stale(timeout=60.0)
    status = await registry.get_status()
    online = await request.app.state.activity_log.get_online_users()
    return JSONResponse({
        "models": status,
        "online_users": len(set(u["user_id"] for u in online)),
        "freed": freed,
    })


@require_admin
async def get_performance_settings(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    settings = getattr(registry, "_perf_settings", {})
    hw = request.app.state.hardware_info
    gpu_vram = hw.gpus[0].vram_mb if hw.gpus else 0

    return JSONResponse({
        "settings": settings,
        "defaults": {
            "num_ctx": 4096,
            "num_gpu": -1,
            "flash_attn": True,
            "kv_cache_type": "q8_0",
            "num_predict": 4096,
        },
        "hardware": {
            "gpu_vram_mb": gpu_vram,
            "ram_mb": hw.ram_mb,
            "cuda": hw.gpus[0].cuda_available if hw.gpus else False,
            "tier": hw.tier,
        },
    })


async def _perf_dispatcher(request: Request):
    if request.method == "PUT":
        return await set_performance_settings(request)
    return await get_performance_settings(request)


@require_admin
async def set_performance_settings(request: Request) -> JSONResponse:
    body = await request.json()
    registry = request.app.state.model_registry
    allowed = {"num_ctx", "num_gpu", "flash_attn", "kv_cache_type", "num_predict", "temperature", "top_p"}
    settings = {k: v for k, v in body.items() if k in allowed}
    if not hasattr(registry, "_perf_settings"):
        registry._perf_settings = {}
    registry._perf_settings.update(settings)
    return JSONResponse({"ok": True, "settings": registry._perf_settings})


routes = [
    Route("/api/models", list_models),
    Route("/api/models/status", model_status),
    Route("/api/models/pulse", model_pulse),
    Route("/api/models/category", set_category, methods=["PUT"]),
    Route("/api/models/preload", preload_model, methods=["POST"]),
    Route("/api/models/queue", queue_status),
    Route("/api/models/performance", _perf_dispatcher, methods=["GET", "PUT"]),
    Route("/api/hardware", hardware_info),
]
