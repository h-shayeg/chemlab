import importlib.util
from pathlib import Path
from typing import Protocol, cast
from urllib.parse import parse_qsl, urlencode

import pytest

from app.core.errors import Unauthorized
from app.modules.auth.telegram import user_from_fields, validate_init_data

BOT_TOKEN = "123456:PRIMARY_TEST_TOKEN"
LEGACY_TOKEN = "654321:LEGACY_TEST_TOKEN"
NOW = 1_700_000_000


class BuildInitData(Protocol):
    def __call__(
        self,
        bot_token: str,
        user_id: int,
        first_name: str,
        username: str | None = None,
        auth_date: int | None = None,
        extra: dict[str, str] | None = None,
    ) -> str: ...


def _load_build_init_data() -> BuildInitData:
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "make_init_data.py"
    spec = importlib.util.spec_from_file_location("make_init_data", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(BuildInitData, module.__dict__["build_init_data"])


build_init_data = _load_build_init_data()


def test_valid_init_data_passes() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", "ali_chem", auth_date=NOW)
    fields = validate_init_data(raw, [BOT_TOKEN], max_age_seconds=3600, now=NOW + 10)
    assert "hash" not in fields
    user = user_from_fields(fields)
    assert user.telegram_id == 42
    assert user.first_name == "Ali"
    assert user.username == "ali_chem"


def test_tampered_field_fails() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", "ali_chem", auth_date=NOW)
    pairs = dict(parse_qsl(raw, strict_parsing=True, keep_blank_values=True))
    pairs["query_id"] = "tampered"
    with pytest.raises(Unauthorized):
        validate_init_data(urlencode(pairs), [BOT_TOKEN], max_age_seconds=3600, now=NOW)


def test_wrong_token_fails() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", None, auth_date=NOW)
    with pytest.raises(Unauthorized):
        validate_init_data(raw, ["999999:WRONG_TOKEN"], max_age_seconds=3600, now=NOW)
    with pytest.raises(Unauthorized):
        validate_init_data(raw, [], max_age_seconds=3600, now=NOW)


def test_legacy_token_passes() -> None:
    raw = build_init_data(LEGACY_TOKEN, 42, "Ali", None, auth_date=NOW)
    fields = validate_init_data(
        raw,
        [BOT_TOKEN, LEGACY_TOKEN],
        max_age_seconds=3600,
        now=NOW,
    )
    assert user_from_fields(fields).telegram_id == 42


def test_expired_auth_date_fails() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", None, auth_date=NOW - 3601)
    with pytest.raises(Unauthorized, match="expired"):
        validate_init_data(raw, [BOT_TOKEN], max_age_seconds=3600, now=NOW)


def test_future_auth_date_fails() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", None, auth_date=NOW + 61)
    with pytest.raises(Unauthorized, match="expired"):
        validate_init_data(raw, [BOT_TOKEN], max_age_seconds=3600, now=NOW)


def test_missing_hash_fails() -> None:
    raw = build_init_data(BOT_TOKEN, 42, "Ali", None, auth_date=NOW)
    pairs = dict(parse_qsl(raw, strict_parsing=True, keep_blank_values=True))
    pairs.pop("hash")
    with pytest.raises(Unauthorized):
        validate_init_data(urlencode(pairs), [BOT_TOKEN], max_age_seconds=3600, now=NOW)


def test_extra_signature_field_passes() -> None:
    raw = build_init_data(
        BOT_TOKEN,
        42,
        "Ali",
        None,
        auth_date=NOW,
        extra={"signature": "ed25519-sample-sig"},
    )
    fields = validate_init_data(raw, [BOT_TOKEN], max_age_seconds=3600, now=NOW)
    assert fields["signature"] == "ed25519-sample-sig"
