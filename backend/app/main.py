from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.core.config import get_settings
from app.core.db import get_engine
from app.core.health import router as health_router
from app.core.redis import get_redis


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await get_engine().dispose()
    await get_redis().aclose()


def create_app() -> FastAPI:
    dev = get_settings().app_env == "dev"
    app = FastAPI(
        title="ChemLab ELN",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if dev else None,
        openapi_url="/api/openapi.json" if dev else None,
        redoc_url=None,
    )
    app.include_router(health_router, prefix="/api/v1")
    return app


app = create_app()
