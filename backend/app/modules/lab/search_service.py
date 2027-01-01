import json
import math
from datetime import date
from typing import Any, NoReturn

from app.core.context import WorkspaceCtx
from app.core.errors import UnprocessableEntity
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import sample_repository
from app.modules.lab.schemas import SampleOut, SearchHitOut


def _invalid(name: str) -> UnprocessableEntity:
    return UnprocessableEntity(
        "Invalid search filter",
        extra={"details": [{"loc": ["query", name], "msg": "Invalid search filter"}]},
    )


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"{value} is not JSON")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Number is out of range")
    return number


def parse_filter(name: str, raw: str | None) -> dict[str, Any] | None:
    """A JSON object to match with `@>`. None when there is nothing to filter on."""
    if raw is None:
        return None
    try:
        value = json.loads(raw, parse_constant=_reject_constant, parse_float=_finite_float)
        # Postgres cannot store NUL or a lone surrogate, so it cannot compare with them either.
        text = json.dumps(value, ensure_ascii=False)
        text.encode()
    except (ValueError, RecursionError) as exc:
        raise _invalid(name) from exc
    if not isinstance(value, dict) or "\\u0000" in text:
        raise _invalid(name)
    return value or None


async def search_samples(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    *,
    q: str | None,
    test_type_code: str | None,
    date_from: date | None,
    date_to: date | None,
    conditions: str | None,
    run_metadata: str | None,
    limit: int | None,
    cursor: str | None,
) -> Page[SearchHitOut]:
    text = (q or "").strip() or None
    for name, value in (("q", text), ("test_type", test_type_code)):
        if value is not None and "\x00" in value:
            raise _invalid(name)

    size = clamp_limit(limit)
    stmt = sample_repository.search_stmt(
        ctx.workspace_id,
        text=text,
        test_type_code=test_type_code,
        date_from=date_from,
        date_to=date_to,
        conditions=parse_filter("conditions", conditions),
        run_metadata=parse_filter("run_metadata", run_metadata),
        limit=size,
        after=decode_cursor(cursor) if cursor else None,
    )
    rows = (await uow.session.execute(stmt)).all()

    next_cursor = None
    if len(rows) > size:
        rows = rows[:size]
        last = rows[-1][0]
        next_cursor = encode_cursor(last.created_at, last.id)

    items = [
        SearchHitOut(**SampleOut.model_validate(sample).model_dump(), project_title=title)
        for sample, title in rows
    ]
    return Page(items=items, next_cursor=next_cursor)
