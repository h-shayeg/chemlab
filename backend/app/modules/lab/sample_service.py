import secrets
from datetime import date
from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Conflict, NotFound
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import repository, sample_repository
from app.modules.lab.models import Sample
from app.modules.lab.schemas import SampleIn, SampleOut, SampleStatus

_QR_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def make_code(prefix: str, day: date, n: int) -> str:
    return f"{prefix}-{day:%y%m%d}-B{n}"


def new_qr_token() -> str:
    return "".join(secrets.choice(_QR_ALPHABET) for _ in range(12))


async def create_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    data: SampleIn,
) -> SampleOut:
    ctx.require(Role.member)
    project = await repository.get(uow.session, ctx.workspace_id, data.project_id)
    if project is None:
        raise NotFound("Project not found")
    if project.status == "archived":
        raise Conflict("Project is archived")
    batch_no = await sample_repository.next_batch_no(
        uow.session,
        ctx.workspace_id,
        data.code_prefix,
        data.synthesis_date,
    )
    sample = Sample(
        workspace_id=ctx.workspace_id,
        project_id=project.id,
        code=make_code(data.code_prefix, data.synthesis_date, batch_no),
        code_prefix=data.code_prefix,
        batch_no=batch_no,
        material_name=data.material_name,
        synthesis_date=data.synthesis_date,
        conditions=data.conditions.model_dump(exclude_unset=True),
        notes=data.notes,
        status=data.status,
        qr_token=new_qr_token(),
        meta=data.metadata,
        created_by=ctx.user_id,
    )
    sample_repository.add(uow.session, sample)
    await uow.session.flush()
    await uow.session.refresh(sample)
    return SampleOut.model_validate(sample)


async def get_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
) -> SampleOut:
    ctx.require(Role.viewer)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    return SampleOut.model_validate(sample)


async def list_samples(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    project_id: UUID,
    status: SampleStatus | None = None,
    prefix: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[SampleOut]:
    ctx.require(Role.viewer)
    project = await repository.get(uow.session, ctx.workspace_id, project_id)
    if project is None:
        raise NotFound("Project not found")
    page_limit = clamp_limit(limit)
    after = decode_cursor(cursor) if cursor is not None else None
    rows = await sample_repository.list_page(
        uow.session,
        ctx.workspace_id,
        project_id,
        status=status,
        prefix=prefix,
        date_from=date_from,
        date_to=date_to,
        limit=page_limit,
        after=after,
    )
    has_more = len(rows) > page_limit
    page_rows = rows[:page_limit]
    next_cursor = (
        encode_cursor(page_rows[-1].created_at, page_rows[-1].id)
        if has_more and page_rows
        else None
    )
    return Page(
        items=[SampleOut.model_validate(row) for row in page_rows],
        next_cursor=next_cursor,
    )
