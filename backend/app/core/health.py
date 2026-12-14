from fastapi import APIRouter, Response, status

from app.core import db, redis

router = APIRouter(tags=["system"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(response: Response) -> dict[str, str]:
    checks = {
        "db": "ok" if await db.check_db() else "fail",
        "redis": "ok" if await redis.check_redis() else "fail",
    }
    if "fail" in checks.values():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return checks
