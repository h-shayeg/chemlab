import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from pydantic import ValidationError

from app.core.errors import Unauthorized
from app.modules.workspaces.schemas import TelegramUserIn


def validate_init_data(
    init_data: str,
    bot_tokens: list[str],
    max_age_seconds: int,
    now: int | None = None,
) -> dict[str, str]:
    try:
        pairs = parse_qsl(init_data, strict_parsing=True, keep_blank_values=True)
    except ValueError as exc:
        raise Unauthorized("Invalid initData") from exc

    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise Unauthorized("Invalid initData")

    received_hash = fields.pop("hash", None)
    auth_date_raw = fields.get("auth_date")
    if not received_hash or auth_date_raw is None:
        raise Unauthorized("Invalid initData")

    try:
        auth_date = int(auth_date_raw)
    except ValueError as exc:
        raise Unauthorized("Invalid initData") from exc

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    dcs_bytes = data_check_string.encode()

    matched = False
    for token in bot_tokens:
        if not token:
            continue
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, dcs_bytes, hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected, received_hash):
            matched = True
            break

    if not matched:
        raise Unauthorized("Invalid initData")

    current_time = int(time.time()) if now is None else now
    if current_time - auth_date > max_age_seconds or auth_date - current_time > 60:
        raise Unauthorized("initData expired")

    return fields


def user_from_fields(fields: dict[str, str]) -> TelegramUserIn:
    raw_user = fields.get("user")
    if not raw_user:
        raise Unauthorized("Invalid initData")

    try:
        parsed = json.loads(raw_user)
    except ValueError as exc:
        raise Unauthorized("Invalid initData") from exc

    if not isinstance(parsed, dict):
        raise Unauthorized("Invalid initData")

    tg_id = parsed.get("id")
    first_name = parsed.get("first_name")
    username = parsed.get("username")
    last_name = parsed.get("last_name")
    language_code = parsed.get("language_code")

    if isinstance(tg_id, bool) or not isinstance(tg_id, int):
        raise Unauthorized("Invalid initData")
    if not isinstance(first_name, str):
        raise Unauthorized("Invalid initData")
    if username is not None and not isinstance(username, str):
        raise Unauthorized("Invalid initData")
    if last_name is not None and not isinstance(last_name, str):
        raise Unauthorized("Invalid initData")
    if language_code is not None and not isinstance(language_code, str):
        raise Unauthorized("Invalid initData")

    try:
        return TelegramUserIn(
            telegram_id=tg_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            language_code=language_code,
        )
    except ValidationError as exc:
        raise Unauthorized("Invalid initData") from exc
