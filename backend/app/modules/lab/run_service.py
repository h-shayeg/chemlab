import copy
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Conflict, NotFound, UnprocessableEntity
from app.core.ids import new_id
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import repository as project_repository
from app.modules.lab import run_repository, sample_repository, test_type_repository
from app.modules.lab.models import TestRun, TestType
from app.modules.lab.run_metadata import validate_run_metadata
from app.modules.lab.run_schemas import RunIn, RunOut, RunPatch, RunRerunIn, RunStatus


async def _insert_run(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    *,
    run_id: UUID,
    sample_id: UUID,
    test_type: TestType,
    run_at: datetime,
    status: RunStatus,
    instrument: str | None,
    operator: str | None,
    notes: str | None,
    metadata: dict[str, Any],
    parent_run_id: UUID | None,
    lineage_root_id: UUID,
    attempt_no: int,
) -> TestRun:
    run = TestRun(
        id=run_id,
        workspace_id=ctx.workspace_id,
        sample_id=sample_id,
        test_type_code=test_type.code,
        run_at=run_at,
        status=status,
        parent_run_id=parent_run_id,
        lineage_root_id=lineage_root_id,
        attempt_no=attempt_no,
        instrument=instrument,
        operator=operator,
        notes=notes,
        meta=metadata,
        schema_version=test_type.schema_version,
        created_by=ctx.user_id,
    )
    run_repository.add(uow.session, run)
    await uow.session.flush()
    await uow.session.refresh(run)
    return run


async def create_run(uow: UnitOfWork, ctx: WorkspaceCtx, data: RunIn) -> RunOut:
    ctx.require(Role.member)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, data.sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    project = await project_repository.get(uow.session, ctx.workspace_id, sample.project_id)
    if project is None:
        raise NotFound("Project not found")
    if project.status == "archived":
        raise Conflict("Project is archived")
    test_type = await test_type_repository.get_active(uow.session, data.test_type_code)
    if test_type is None:
        raise UnprocessableEntity(
            "Unknown test type",
            extra={
                "details": [
                    {"loc": ["body", "test_type_code"], "msg": "Unknown test type"},
                ],
            },
        )
    validate_run_metadata(test_type.metadata_schema, data.metadata)

    run_id = new_id()
    run = await _insert_run(
        uow,
        ctx,
        run_id=run_id,
        sample_id=sample.id,
        test_type=test_type,
        run_at=data.run_at,
        status=data.status,
        instrument=data.instrument,
        operator=data.operator,
        notes=data.notes,
        metadata=data.metadata,
        parent_run_id=None,
        lineage_root_id=run_id,
        attempt_no=1,
    )
    return RunOut.model_validate(run)


async def get_run(uow: UnitOfWork, ctx: WorkspaceCtx, run_id: UUID) -> RunOut:
    ctx.require(Role.viewer)
    run = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if run is None:
        raise NotFound("Run not found")
    return RunOut.model_validate(run)


async def update_run(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    run_id: UUID,
    patch: RunPatch,
) -> RunOut:
    ctx.require(Role.member)
    run = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if run is None:
        raise NotFound("Run not found")

    updates = patch.model_dump(exclude_unset=True)
    if "metadata" in updates:
        test_type = await test_type_repository.get(uow.session, run.test_type_code)
        if test_type is None:
            raise NotFound("Test type not found")
        metadata = updates.pop("metadata")
        validate_run_metadata(test_type.metadata_schema, metadata)
        run.meta = metadata
        run.schema_version = test_type.schema_version

    for field, value in updates.items():
        setattr(run, field, value)

    await uow.session.flush()
    await uow.session.refresh(run)
    return RunOut.model_validate(run)


async def delete_run(uow: UnitOfWork, ctx: WorkspaceCtx, run_id: UUID) -> None:
    ctx.require(Role.admin)
    run = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if run is None:
        raise NotFound("Run not found")
    if await run_repository.has_live_children(uow.session, ctx.workspace_id, run_id):
        raise Conflict("Run has reruns")
    run.deleted_at = func.now()
    await uow.session.flush()


async def rerun(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    run_id: UUID,
    data: RunRerunIn,
) -> RunOut:
    ctx.require(Role.member)
    parent = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if parent is None:
        raise NotFound("Run not found")
    sample = await sample_repository.get(uow.session, ctx.workspace_id, parent.sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    project = await project_repository.get(uow.session, ctx.workspace_id, sample.project_id)
    if project is None:
        raise NotFound("Project not found")
    if project.status == "archived":
        raise Conflict("Project is archived")
    test_type = await test_type_repository.get(uow.session, parent.test_type_code)
    if test_type is None:
        raise NotFound("Test type not found")

    metadata = copy.deepcopy(parent.meta) if data.metadata is None else data.metadata
    validate_run_metadata(test_type.metadata_schema, metadata)

    child = await _insert_run(
        uow,
        ctx,
        run_id=new_id(),
        sample_id=parent.sample_id,
        test_type=test_type,
        run_at=data.run_at,
        status=data.status,
        # Absent means "copy from the parent"; an explicit null means "leave it empty".
        instrument=data.instrument if "instrument" in data.model_fields_set else parent.instrument,
        operator=data.operator if "operator" in data.model_fields_set else parent.operator,
        notes=data.notes,
        metadata=metadata,
        parent_run_id=parent.id,
        lineage_root_id=parent.lineage_root_id,
        attempt_no=parent.attempt_no + 1,
    )
    return RunOut.model_validate(child)


async def get_lineage(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    run_id: UUID,
) -> list[RunOut]:
    ctx.require(Role.viewer)
    run = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if run is None:
        raise NotFound("Run not found")
    rows = await run_repository.list_lineage(uow.session, ctx.workspace_id, run.lineage_root_id)
    return [RunOut.model_validate(row) for row in rows]


async def list_sample_runs(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
    *,
    test_type_code: str | None = None,
    status: RunStatus | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[RunOut]:
    ctx.require(Role.viewer)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    page_limit = clamp_limit(limit)
    after = decode_cursor(cursor) if cursor is not None else None
    rows = await run_repository.list_for_sample(
        uow.session,
        ctx.workspace_id,
        sample_id,
        test_type_code=test_type_code,
        status=status,
        limit=page_limit,
        after=after,
    )
    has_more = len(rows) > page_limit
    page_rows = rows[:page_limit]
    next_cursor = (
        encode_cursor(page_rows[-1].run_at, page_rows[-1].id) if has_more and page_rows else None
    )
    return Page(
        items=[RunOut.model_validate(row) for row in page_rows],
        next_cursor=next_cursor,
    )
