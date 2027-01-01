from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.core.config import get_settings
from app.core.db import get_engine
from app.core.error_handlers import install_error_handlers
from app.core.health import router as health_router
from app.core.logging import configure_logging, request_context
from app.core.queue import close_queue
from app.core.redis import get_redis
from app.core.telegram import close_telegram
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.lab.qr_router import label_router, qr_router
from app.modules.lab.router import router as projects_router
from app.modules.lab.run_router import router as runs_router
from app.modules.lab.sample_router import router as samples_router
from app.modules.lab.search_router import router as search_router
from app.modules.lab.test_type_router import router as test_types_router
from app.modules.reports.router import router as reports_router
from app.modules.storage.provider import close_storage
from app.modules.storage.router import inbox_router
from app.modules.storage.router import router as files_router
from app.modules.workspaces.router import router as teams_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_telegram()
    await close_storage()
    await close_queue()
    await get_engine().dispose()
    await get_redis().aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.app_env)
    dev = settings.app_env == "dev"
    app = FastAPI(
        title="ChemLab ELN",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if dev else None,
        openapi_url="/api/openapi.json" if dev else None,
        redoc_url=None,
    )
    install_error_handlers(app)
    app.middleware("http")(request_context)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(teams_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(projects_router, prefix="/api/v1")
    app.include_router(samples_router, prefix="/api/v1")
    app.include_router(test_types_router, prefix="/api/v1")
    app.include_router(runs_router, prefix="/api/v1")
    app.include_router(files_router, prefix="/api/v1")
    app.include_router(inbox_router, prefix="/api/v1")
    app.include_router(reports_router, prefix="/api/v1")
    app.include_router(search_router, prefix="/api/v1")
    app.include_router(qr_router, prefix="/api/v1")
    app.include_router(label_router, prefix="/api/v1")
    return app


app = create_app()
