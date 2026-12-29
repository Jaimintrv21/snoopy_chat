from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from .config import AppConfig
from .logging_config import setup_logging
from .hardware import detect_hardware
from .adapters.auth.session import SessionManager
from .adapters.database.mongodb import MongoDB
from .adapters.database.user_repo import MongoUserRepository
from .adapters.database.chat_repo import MongoChatRepository
from .adapters.database.activity_repo import MongoActivityLog
from .adapters.database.connector_repo import MongoConnectorRepository
from .adapters.models.ollama_adapter import OllamaAdapter
from .adapters.models.llamacpp_adapter import LlamaCppAdapter
from .adapters.models.registry import InMemoryModelRegistry
from .api.middleware.security import CSPMiddleware, CsrfMiddleware
from .api.routes import health, auth, chat, models, connector, admin, sse

log = logging.getLogger(__name__)


def create_app() -> Starlette:
    config = AppConfig.load()
    setup_logging(config.log.dir, config.log.level)

    all_routes = []
    all_routes.extend(health.routes)
    all_routes.extend(auth.routes)
    all_routes.extend(chat.routes)
    all_routes.extend(models.routes)
    all_routes.extend(connector.routes)
    all_routes.extend(admin.routes)
    all_routes.extend(sse.routes)

    frontend_dist = config.root_dir / "frontend" / "dist"
    if frontend_dist.exists():
        all_routes.append(Mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets"))
        all_routes.append(Mount("/fonts", StaticFiles(directory=str(frontend_dist / "fonts")), name="fonts"))
        all_routes.append(Mount("/icons", StaticFiles(directory=str(frontend_dist / "icons")), name="icons"))
        all_routes.append(Mount("/images", StaticFiles(directory=str(frontend_dist / "images")), name="images"))

    @asynccontextmanager
    async def lifespan(app):
        log.info("Snoopy Chat starting...", extra={"component": "system", "event": "startup"})

        app.state.config = config
        app.state.hardware_info = detect_hardware()
        app.state.app_settings = {
            "self_signup": True,
            "home_network": False,
        }

        app.state.session_manager = SessionManager(
            config.auth.secret_key,
            config.auth.cookie_name,
            config.auth.cookie_max_age,
        )

        db = MongoDB(config.database.mongo_uri, config.database.mongo_db)
        connected = await db.connect()
        app.state.db = db

        if connected:
            app.state.user_repo = MongoUserRepository(db)
            app.state.chat_repo = MongoChatRepository(db)
            app.state.activity_log = MongoActivityLog(db)
            app.state.connector_repo = MongoConnectorRepository(db)
        else:
            log.warning("MongoDB not available — auth and chat will not work",
                       extra={"component": "system", "event": "startup_degraded"})

        registry = InMemoryModelRegistry()

        main_ollama = OllamaAdapter(config.models.ollama_host, pc_name="main")
        registry.add_ollama(main_ollama)

        import json
        paths_file = config.root_dir / "runtime" / "paths.json"
        llama_server_path = ""
        if paths_file.exists():
            paths = json.loads(paths_file.read_text(encoding="utf-8"))
            llama_server_path = paths.get("llama_server", "")

        if llama_server_path:
            llamacpp = LlamaCppAdapter(
                llama_server_path,
                config.models.chat_models_dir,
            )
            registry.set_llamacpp(llamacpp)

        await registry.discover_models()
        app.state.model_registry = registry

        if connected:
            pcs = await app.state.connector_repo.list_pcs()
            for pc in pcs:
                if pc.enabled and pc.status.value == "approved":
                    adapter = OllamaAdapter(pc.endpoint, pc_name=pc.name)
                    registry.add_ollama(adapter)

            if pcs:
                await registry.discover_models()

        log.info("Snoopy Chat ready", extra={"component": "system", "event": "startup_complete"})

        yield

        log.info("Snoopy Chat shutting down", extra={"component": "system", "event": "shutdown"})
        if hasattr(app.state, "db"):
            await app.state.db.close()

    app = Starlette(
        routes=all_routes,
        lifespan=lifespan,
    )

    app.add_middleware(CSPMiddleware)
    app.add_middleware(CsrfMiddleware)

    if frontend_dist.exists():
        from starlette.responses import FileResponse
        from starlette.routing import Route

        async def spa_fallback(request):
            file_path = frontend_dist / request.path_params.get("path", "")
            if file_path.is_file():
                return FileResponse(str(file_path))
            return FileResponse(str(frontend_dist / "index.html"))

        app.routes.append(Route("/{path:path}", spa_fallback))

    return app


app = create_app()
