import base64
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.core.errors import BadRequest

DEFAULT_LIMIT = 20
MAX_LIMIT = 50


def clamp_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_LIMIT
    return max(1, min(limit, MAX_LIMIT))


def encode_cursor(created_at: datetime, id_: UUID) -> str:
    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")
    raw = f"{created_at.isoformat()}|{id_}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    if not cursor or "=" in cursor:
        raise BadRequest("Invalid cursor")
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True).decode()
        ts_str, id_str = raw.split("|")
        created_at = datetime.fromisoformat(ts_str)
        id_ = UUID(id_str)
    except ValueError as exc:
        raise BadRequest("Invalid cursor") from exc
    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise BadRequest("Invalid cursor")
    return created_at, id_


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
