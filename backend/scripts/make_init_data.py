from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
from urllib.parse import urlencode


def build_init_data(
    bot_token: str,
    user_id: int,
    first_name: str,
    username: str | None = None,
    auth_date: int | None = None,
    extra: dict[str, str] | None = None,
) -> str:
    user: dict[str, str | int] = {
        "id": user_id,
        "first_name": first_name,
    }
    if username is not None:
        user["username"] = username

    fields: dict[str, str] = {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps(user, separators=(",", ":")),
    }
    if extra:
        fields.update(extra)

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()
    fields["hash"] = signature
    return urlencode(fields)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate signed Telegram WebApp initData.")
    parser.add_argument("--user-id", type=int, default=1001)
    parser.add_argument("--first-name", type=str, default="Dev")
    parser.add_argument("--username", type=str, default=None)
    args = parser.parse_args()

    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not bot_token:
        sys.stderr.write("Error: TELEGRAM_BOT_TOKEN environment variable is empty.\n")
        raise SystemExit(1)

    init_data = build_init_data(
        bot_token=bot_token,
        user_id=args.user_id,
        first_name=args.first_name,
        username=args.username,
    )
    sys.stdout.write(f"{init_data}\n")


if __name__ == "__main__":
    main()
