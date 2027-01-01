from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import JSONResponse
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
from .adapters.models.request_queue import RequestQueue
from .adapters.workspace.local_workspace import LocalWorkspace
from .adapters.memory.neo4j_store import Neo4jMemoryStore
from .adapters.memory.retriever import MemoryRetriever
from .adapters.memory.extractor import FactExtractor
from .agent.loop import AgentLoop
from .connector.checkin import CheckInListener
from .connector.router import ModelRouter
from .api.middleware.security import CSPMiddleware, CsrfMiddleware
from .adapters.database.skill_repo import MongoSkillRepository
from .adapters.database.audit_repo import AuditLog
from .adapters.database.task_repo import TaskRepository
from .scheduler.reminders import ReminderScheduler
from .api.routes import health, auth, chat, models, connector, admin, sse, workspace, agent, memory, skills, backup, logs, analytics, warnings, tasks

log = logging.getLogger(__name__)


def create_app() -> Starlette:
    config = AppConfig.load()
    setup_logging(config.log.dir, config.log.level,
                  mongo_uri=config.database.mongo_uri, mongo_db=config.database.mongo_db)

    all_routes = []
    all_routes.extend(health.routes)
    all_routes.extend(auth.routes)
    all_routes.extend(chat.routes)
    all_routes.extend(models.routes)
    all_routes.extend(connector.routes)
    all_routes.extend(admin.routes)
    all_routes.extend(sse.routes)
    all_routes.extend(workspace.routes)
    all_routes.extend(agent.routes)
    all_routes.extend(memory.routes)
    all_routes.extend(skills.routes)
    all_routes.extend(backup.routes)
    all_routes.extend(logs.routes)
    all_routes.extend(analytics.routes)
    all_routes.extend(warnings.routes)
    all_routes.extend(tasks.routes)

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
        app.state.mongo = db

        if connected:
            app.state.user_repo = MongoUserRepository(db)
            app.state.chat_repo = MongoChatRepository(db)
            app.state.activity_log = MongoActivityLog(db)
            app.state.connector_repo = MongoConnectorRepository(db)
            app.state.audit_log = AuditLog(db)
        else:
            log.warning("MongoDB not available — auth and chat will not work",
                       extra={"component": "system", "event": "startup_degraded"})

        if connected:
            app.state.skill_store = MongoSkillRepository(db)
        else:
            app.state.skill_store = None

        registry = InMemoryModelRegistry()

        main_ollama = OllamaAdapter(config.models.ollama_host, pc_name="main")
        registry.add_ollama(main_ollama)

        import json
        paths_file = config.root_dir / "runtime" / "paths.json"
        llama_server_path = ""
        if paths_file.exists():
            paths = json.loads(paths_file.read_text(encoding="utf-8-sig"))
            llama_server_path = paths.get("llama_server", "")

        if llama_server_path:
            llamacpp = LlamaCppAdapter(
                llama_server_path,
                config.models.chat_models_dir,
            )
            registry.set_llamacpp(llamacpp)

        await registry.discover_models()
        app.state.model_registry = registry
        app.state.request_queue = RequestQueue(max_concurrent=2)

        backup_dir = str(config.root_dir / "data" / "backups")
        ws = LocalWorkspace(backup_dir=backup_dir)
        app.state.workspace = ws
        app.state.agent_loop = AgentLoop(
            workspace=ws,
            llm_provider=main_ollama,
            model="",
        )

        if connected:
            task_repo = TaskRepository(db)
            await task_repo.ensure_indexes()
            app.state.task_repo = task_repo

            from .api.routes.sse import broadcast_status
            reminder_scheduler = ReminderScheduler(task_repo, broadcast_status)
            reminder_scheduler.start()
            app.state.reminder_scheduler = reminder_scheduler
        else:
            app.state.task_repo = None
            app.state.reminder_scheduler = None

        if connected:
            pcs = await app.state.connector_repo.list_pcs()
            for pc in pcs:
                if pc.enabled and pc.status.value == "approved":
                    adapter = OllamaAdapter(pc.endpoint, pc_name=pc.name)
                    registry.add_ollama(adapter)

            if pcs:
                await registry.discover_models()

        if connected:
            checkin = CheckInListener(app.state.connector_repo)
            app.state.checkin_listener = checkin
            app.state.model_router = ModelRouter(app.state.connector_repo)

            import asyncio
            import uvicorn

            checkin_app = checkin.create_app()
            checkin_config = uvicorn.Config(
                checkin_app, host="0.0.0.0", port=8765,
                log_level="warning",
            )
            checkin_server = uvicorn.Server(checkin_config)
            app.state._checkin_server = checkin_server
            app.state._checkin_task = asyncio.create_task(checkin_server.serve())
            log.info("Check-in listener started on port 8765",
                     extra={"component": "connector", "event": "checkin_start"})
        else:
            app.state.checkin_listener = None
            app.state.model_router = ModelRouter.__new__(ModelRouter)
            app.state.model_router._repo = None
            app.state.model_router._active_slots = {}
            app.state.model_router._slot_counter = 0

        neo4j_store = Neo4jMemoryStore(
            config.database.neo4j_uri,
            config.database.neo4j_user,
            config.database.neo4j_password,
        )
        neo4j_connected = await neo4j_store.connect()
        if neo4j_connected:
            app.state.memory_store = neo4j_store
            app.state.memory_retriever = MemoryRetriever(neo4j_store)
            app.state.fact_extractor = FactExtractor(neo4j_store, registry=registry)
            app.state.fact_extractor.start()
        else:
            app.state.memory_store = None
            app.state.memory_retriever = None
            app.state.fact_extractor = None
            log.warning("Neo4j not available — memory features disabled",
                        extra={"component": "system", "event": "startup_degraded"})

        log.info("Snoopy Chat ready", extra={"component": "system", "event": "startup_complete"})

        yield

        log.info("Snoopy Chat shutting down", extra={"component": "system", "event": "shutdown"})
        if hasattr(app.state, "reminder_scheduler") and app.state.reminder_scheduler:
            app.state.reminder_scheduler.stop()
        if hasattr(app.state, "_checkin_server") and app.state._checkin_server:
            app.state._checkin_server.should_exit = True
        if hasattr(app.state, "fact_extractor") and app.state.fact_extractor:
            app.state.fact_extractor.stop()
        if hasattr(app.state, "memory_store") and app.state.memory_store:
            await neo4j_store.close()
        if hasattr(app.state, "db"):
            await app.state.db.close()

    app = Starlette(
        routes=all_routes,
        lifespan=lifespan,
    )

    from .api.middleware.auth import AuthenticationError, AuthorizationError

    async def auth_error_handler(request, exc):
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    async def authz_error_handler(request, exc):
        return JSONResponse({"error": "Admin access required"}, status_code=403)

    app.exception_handlers[AuthenticationError] = auth_error_handler
    app.exception_handlers[AuthorizationError] = authz_error_handler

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
