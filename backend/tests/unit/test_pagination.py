import base64
from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.core.errors import BadRequest
from app.core.ids import new_id
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    now = datetime(2026, 12, 14, 12, 30, 45, 123456, tzinfo=UTC)
    item_id = new_id()
    cursor = encode_cursor(now, item_id)
    assert "=" not in cursor
    decoded_dt, decoded_id = decode_cursor(cursor)
    assert decoded_dt == now
    assert decoded_id == item_id


def test_encode_cursor_rejects_naive_datetime() -> None:
    naive = datetime(2026, 12, 14, 12, 30, 0)
    with pytest.raises(ValueError):
        encode_cursor(naive, new_id())


@pytest.mark.parametrize(
    "bad_cursor",
    [
        "",
        "not-valid-base64!!!",
        base64.urlsafe_b64encode(b"no-separator").decode("ascii").rstrip("="),
        base64.urlsafe_b64encode(b"2026-12-14T12:30:00|not-a-uuid").decode("ascii").rstrip("="),
        base64.urlsafe_b64encode(f"2026-12-14T12:30:00|{UUID(int=1)}".encode())
        .decode("ascii")
        .rstrip("="),
    ],
)
def test_decode_cursor_rejects_invalid_and_naive(bad_cursor: str) -> None:
    with pytest.raises(BadRequest):
        decode_cursor(bad_cursor)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, 20),
        (-10, 1),
        (0, 1),
        (1, 1),
        (25, 25),
        (50, 50),
        (100, 50),
    ],
)
def test_clamp_limit(raw: int | None, expected: int) -> None:
    assert clamp_limit(raw) == expected


def test_page_model_dump() -> None:
    page = Page[int](items=[1, 2, 3])
    assert page.model_dump() == {"items": [1, 2, 3], "next_cursor": None}
