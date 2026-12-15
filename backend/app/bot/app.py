from typing import TypedDict

from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from app.bot import handlers
from app.core.config import Settings

ALLOWED_UPDATES: list[str] = ["message", "callback_query", "chat_member", "my_chat_member"]


class WebhookArgs(TypedDict):
    url: str
    secret_token: str
    allowed_updates: list[str]


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    if handlers.router.parent_router is not None:
        handlers.router._parent_router = None
    dp.include_router(handlers.router)
    return dp


async def _healthz(_request: web.Request) -> web.Response:
    return web.Response(text="ok")


def build_web_app(bot: Bot | None, dp: Dispatcher, secret: str) -> web.Application:
    app = web.Application()
    app.router.add_get("/tg/healthz", _healthz)
    if bot is not None:
        handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot,
            secret_token=secret,
            handle_in_background=False,
        )
        handler.register(app, path="/tg/webhook")
        setup_application(app, dp, bot=bot)
    return app


def webhook_args(settings: Settings) -> WebhookArgs:
    return {
        "url": f"https://{settings.domain}/tg/webhook",
        "secret_token": settings.telegram_webhook_secret,
        "allowed_updates": list(ALLOWED_UPDATES),
    }
