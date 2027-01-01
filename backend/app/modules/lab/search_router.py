from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import WorkspaceCtxDep
from app.core.gate import GateDep
from app.core.pagination import Page
from app.core.uow import UowDep
from app.modules.lab import search_service
from app.modules.lab.schemas import SearchHitOut

router = APIRouter(prefix="/w/{ws}", tags=["search"], dependencies=[GateDep])

JsonFilter = Annotated[str | None, Query(max_length=1000, description="JSON object")]


@router.get("/search", response_model=Page[SearchHitOut])
async def search(
    ctx: WorkspaceCtxDep,
    uow: UowDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    test_type: Annotated[str | None, Query(max_length=20)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    conditions: JsonFilter = None,
    run_metadata: JsonFilter = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[SearchHitOut]:
    return await search_service.search_samples(
        uow,
        ctx,
        q=q,
        test_type_code=test_type,
        date_from=date_from,
        date_to=date_to,
        conditions=conditions,
        run_metadata=run_metadata,
        limit=limit,
        cursor=cursor,
    )
