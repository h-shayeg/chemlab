from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Conflict, NotFound, UnprocessableEntity
from app.core.ids import new_id
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import repository as project_repository
from app.modules.lab import run_repository, sample_repository, test_type_repository
from app.modules.lab.models import TestRun
from app.modules.lab.run_metadata import validate_run_metadata
from app.modules.lab.run_schemas import RunIn, RunOut, RunStatus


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
    run = TestRun(
        id=run_id,
        workspace_id=ctx.workspace_id,
        sample_id=sample.id,
        test_type_code=test_type.code,
        run_at=data.run_at,
        status=data.status,
        parent_run_id=None,
        lineage_root_id=run_id,
        attempt_no=1,
        instrument=data.instrument,
        operator=data.operator,
        notes=data.notes,
        meta=data.metadata,
        schema_version=test_type.schema_version,
        created_by=ctx.user_id,
    )
    run_repository.add(uow.session, run)
    await uow.session.flush()
    await uow.session.refresh(run)
    return RunOut.model_validate(run)


async def get_run(uow: UnitOfWork, ctx: WorkspaceCtx, run_id: UUID) -> RunOut:
    ctx.require(Role.viewer)
    run = await run_repository.get(uow.session, ctx.workspace_id, run_id)
    if run is None:
        raise NotFound("Run not found")
    return RunOut.model_validate(run)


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
