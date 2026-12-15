import argparse
import asyncio
import sys

import structlog
from aiogram import Bot
from aiohttp import web

from app.bot.app import ALLOWED_UPDATES, build_dispatcher, build_web_app, webhook_args
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def _require_token(settings: Settings) -> str:
    token = settings.telegram_bot_token.strip()
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is required")
    return token


def _run_serve(settings: Settings) -> None:
    configure_logging(settings.app_env)
    log = structlog.get_logger()
    token = settings.telegram_bot_token.strip()
    bot: Bot | None = None
    if not token:
        log.warning("bot_disabled")
    else:
        bot = Bot(token=token)
    dp = build_dispatcher()
    app = build_web_app(bot, dp, settings.telegram_webhook_secret)
    web.run_app(app, host="0.0.0.0", port=8080)  # noqa: S104


async def _run_set_webhook(settings: Settings) -> None:
    token = _require_token(settings)
    if not settings.telegram_webhook_secret.strip():
        sys.exit("TELEGRAM_WEBHOOK_SECRET is required")
    bot = Bot(token=token)
    try:
        result = await bot.set_webhook(**webhook_args(settings))
        print(result)
    finally:
        await bot.session.close()


async def _run_delete_webhook(settings: Settings) -> None:
    token = _require_token(settings)
    bot = Bot(token=token)
    try:
        result = await bot.delete_webhook()
        print(result)
    finally:
        await bot.session.close()


async def _run_polling(settings: Settings) -> None:
    configure_logging(settings.app_env)
    if settings.app_env == "prod":
        sys.exit("polling is disabled in prod")
    token = _require_token(settings)
    bot = Bot(token=token)
    dp = build_dispatcher()
    try:
        await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
    finally:
        await bot.session.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.bot")
    parser.add_argument(
        "command",
        nargs="?",
        default="serve",
        choices=["serve", "set-webhook", "delete-webhook", "polling"],
    )
    command = str(parser.parse_args(argv).command)
    settings = get_settings()

    if command == "serve":
        _run_serve(settings)
    elif command == "set-webhook":
        asyncio.run(_run_set_webhook(settings))
    elif command == "delete-webhook":
        asyncio.run(_run_delete_webhook(settings))
    else:
        asyncio.run(_run_polling(settings))


if __name__ == "__main__":
    main()
