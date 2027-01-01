import copy
import secrets
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import func

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Conflict, NotFound
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import repository, sample_repository
from app.modules.lab.models import Project, Sample
from app.modules.lab.schemas import (
    SampleIn,
    SampleOut,
    SamplePatch,
    SampleRepeatIn,
    SampleStatus,
)

_QR_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def make_code(prefix: str, day: date, n: int) -> str:
    return f"{prefix}-{day:%y%m%d}-B{n}"


def new_qr_token() -> str:
    return "".join(secrets.choice(_QR_ALPHABET) for _ in range(12))


async def _insert_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    *,
    project: Project,
    code_prefix: str,
    material_name: str,
    synthesis_date: date,
    conditions: dict[str, Any],
    notes: str | None,
    status: SampleStatus,
    meta: dict[str, Any],
    parent_sample_id: UUID | None = None,
) -> Sample:
    batch_no = await sample_repository.next_batch_no(
        uow.session,
        ctx.workspace_id,
        code_prefix,
        synthesis_date,
    )
    sample = Sample(
        workspace_id=ctx.workspace_id,
        project_id=project.id,
        code=make_code(code_prefix, synthesis_date, batch_no),
        code_prefix=code_prefix,
        batch_no=batch_no,
        material_name=material_name,
        synthesis_date=synthesis_date,
        conditions=conditions,
        notes=notes,
        status=status,
        parent_sample_id=parent_sample_id,
        qr_token=new_qr_token(),
        meta=meta,
        created_by=ctx.user_id,
    )
    sample_repository.add(uow.session, sample)
    await uow.session.flush()
    await uow.session.refresh(sample)
    return sample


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
    sample = await _insert_sample(
        uow,
        ctx,
        project=project,
        code_prefix=data.code_prefix,
        material_name=data.material_name,
        synthesis_date=data.synthesis_date,
        conditions=data.conditions.model_dump(exclude_unset=True),
        notes=data.notes,
        status=data.status,
        meta=data.metadata,
    )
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


async def list_recent_samples(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    limit: int,
) -> list[SampleOut]:
    """Newest samples across all active projects."""
    ctx.require(Role.viewer)
    rows = await sample_repository.list_recent_active(uow.session, ctx.workspace_id, limit)
    return [SampleOut.model_validate(row) for row in rows]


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


async def update_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
    patch: SamplePatch,
) -> SampleOut:
    ctx.require(Role.member)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    updates = patch.model_dump(exclude_unset=True)
    if "conditions" in updates and patch.conditions is not None:
        updates["conditions"] = patch.conditions.model_dump(exclude_unset=True)
    if "metadata" in updates:
        updates["meta"] = updates.pop("metadata")
    for field, value in updates.items():
        setattr(sample, field, value)
    if updates:
        await uow.session.flush()
        await uow.session.refresh(sample)
    return SampleOut.model_validate(sample)


async def delete_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
) -> None:
    ctx.require(Role.admin)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    sample.deleted_at = func.now()
    await uow.session.flush()


async def repeat_sample(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
    data: SampleRepeatIn,
) -> SampleOut:
    ctx.require(Role.member)
    parent = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if parent is None:
        raise NotFound("Sample not found")
    project = await repository.get(uow.session, ctx.workspace_id, parent.project_id)
    if project is None:
        raise NotFound("Project not found")
    if project.status == "archived":
        raise Conflict("Project is archived")
    sample = await _insert_sample(
        uow,
        ctx,
        project=project,
        code_prefix=parent.code_prefix,
        material_name=data.material_name
        if data.material_name is not None
        else parent.material_name,
        synthesis_date=data.synthesis_date,
        conditions=copy.deepcopy(parent.conditions),
        notes=data.notes,
        status=data.status,
        meta={},
        parent_sample_id=parent.id,
    )
    return SampleOut.model_validate(sample)
