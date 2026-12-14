import httpx
from fastapi import FastAPI

from app.core.error_handlers import install_error_handlers
from app.core.errors import GateRequired, NotFound


def _make_app() -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/not-found")
    async def raise_not_found() -> None:
        raise NotFound("Sample missing")

    @app.get("/gate")
    async def raise_gate() -> None:
        raise GateRequired()

    @app.get("/boom")
    async def raise_boom() -> None:
        raise RuntimeError("secret details")

    @app.get("/items")
    async def read_items(limit: int) -> dict[str, int]:
        return {"limit": limit}

    return app


def _has_key(obj: object, target: str) -> bool:
    if isinstance(obj, dict):
        return target in obj or any(_has_key(v, target) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_key(v, target) for v in obj)
    return False


async def test_domain_errors() -> None:
    transport = httpx.ASGITransport(app=_make_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r1 = await client.get("/not-found")
        assert r1.status_code == 404
        assert r1.json() == {"error": {"code": "NOT_FOUND", "message": "Sample missing"}}

        r2 = await client.get("/gate")
        assert r2.status_code == 403
        assert r2.json() == {
            "error": {"code": "GATE_REQUIRED", "message": "Join the channel first"}
        }


async def test_validation_error_strips_input() -> None:
    transport = httpx.ASGITransport(app=_make_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/items", params={"limit": "not-an-int"})
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Invalid request"
    assert isinstance(body["error"]["details"], list)
    assert len(body["error"]["details"]) == 1
    assert set(body["error"]["details"][0].keys()) == {"loc", "msg"}
    assert not _has_key(body, "input")


async def test_unhandled_error() -> None:
    transport = httpx.ASGITransport(app=_make_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/boom")
    assert resp.status_code == 500
    assert resp.json() == {"error": {"code": "INTERNAL", "message": "Internal error"}}
