import logging
from contextlib import asynccontextmanager

from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alembic import command
from app import __version__
from app.api.routers import router
from app.api.studio_routes import router as studio_router
from app.application.render import recover_interrupted
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_session_factory
from app.core.errors import install_error_handlers
from app.core.logging import setup_logging
from app.core.paths import bundle_dir, resolve_tool
from app.infrastructure import processes
from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.task_runner import TaskRunner
from app.infrastructure.workspace import Workspace

log = logging.getLogger(__name__)
BACKEND_DIR = bundle_dir()  # apps/backend in a checkout, sys._MEIPASS in a frozen build


def run_migrations(database_url: str) -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(cfg, "head")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    workspace = Workspace(settings.workspace_root)
    workspace.ensure_layout()
    setup_logging(settings.log_level, workspace.root / "logs")
    db_url = settings.resolved_database_url
    run_migrations(db_url)
    engine = make_engine(db_url)
    factory = make_session_factory(engine)
    recovered = recover_interrupted(factory)
    if recovered:
        log.warning("Marked %d interrupted task(s) as FAILED", recovered)
    runner = TaskRunner(max_workers=1)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        runner.shutdown()
        processes.terminate_all()
        engine.dispose()

    app = FastAPI(title="Local AI Content Studio", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.workspace = workspace
    app.state.engine = engine
    app.state.session_factory = factory
    app.state.runner = runner
    app.state.ffmpeg = FFmpegAdapter(
        resolve_tool("ffmpeg", settings.ffmpeg_path), resolve_tool("ffprobe", settings.ffprobe_path)
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"]
    )
    install_error_handlers(app)
    app.include_router(router)
    app.include_router(studio_router)
    return app


def app_factory() -> FastAPI:  # uvicorn --factory app.main:app_factory
    return create_app()


def run() -> None:
    """Dev entrypoint (`npm run dev:backend`). Desktop/production entrypoint is app.desktop."""
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app_factory", factory=True, host=s.host, port=s.port, log_level=s.log_level.lower())


if __name__ == "__main__":
    run()
