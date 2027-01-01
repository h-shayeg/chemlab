"""Reads what a report is about. Every query is limited to the caller's workspace."""

from datetime import datetime
from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import NotFound
from app.core.uow import UnitOfWork
from app.modules.lab import repository as projects
from app.modules.lab import run_repository, sample_repository, test_type_repository
from app.modules.lab.models import Project, Sample, TestRun
from app.modules.reports.document import (
    LOCAL_TIME,
    ReportData,
    RunData,
    SampleData,
    TypeInfo,
)

# Keeps one report within the worker's memory and time.
MAX_SAMPLES = 500
MAX_RUNS = 2000


class ReportTooLarge(Exception):
    pass


async def find_scope(
    uow: UnitOfWork, ctx: WorkspaceCtx, scope_type: str, scope_id: UUID
) -> tuple[Project, Sample | None, TestRun | None]:
    """The project, and the sample or run when the scope is narrower. Else NotFound."""
    ctx.require(Role.viewer)
    session, ws = uow.session, ctx.workspace_id
    run = sample = None
    if scope_type == "run":
        run = await run_repository.get(session, ws, scope_id)
        if run is None:
            raise NotFound("Run not found")
        scope_id = run.sample_id
    if scope_type != "project":
        sample = await sample_repository.get(session, ws, scope_id)
        if sample is None:
            raise NotFound("Sample not found")
        scope_id = sample.project_id
    project = await projects.get(session, ws, scope_id)
    if project is None:
        raise NotFound("Project not found")
    return project, sample, run


async def collect(
    uow: UnitOfWork, ctx: WorkspaceCtx, scope_type: str, scope_id: UUID
) -> ReportData:
    project, sample, run = await find_scope(uow, ctx, scope_type, scope_id)
    session, ws = uow.session, ctx.workspace_id

    if sample is None:
        samples = await sample_repository.list_for_project(session, ws, project.id, MAX_SAMPLES + 1)
        if len(samples) > MAX_SAMPLES:
            raise ReportTooLarge()
    else:
        samples = [sample]

    if run is None:
        runs = await run_repository.list_for_samples(
            session, ws, [s.id for s in samples], MAX_RUNS + 1
        )
        if len(runs) > MAX_RUNS:
            raise ReportTooLarge()
    else:
        runs = [run]

    by_sample: dict[UUID, list[RunData]] = {s.id: [] for s in samples}
    for item in runs:
        by_sample[item.sample_id].append(
            RunData(
                test_type_code=item.test_type_code,
                run_at=item.run_at,
                status=item.status,
                attempt_no=item.attempt_no,
                instrument=item.instrument,
                operator=item.operator,
                notes=item.notes,
                metadata=item.meta,
            )
        )
    return ReportData(
        title=project.title,
        description=project.description,
        created_on=datetime.now(LOCAL_TIME).date(),
        samples=[
            SampleData(
                code=s.code,
                material_name=s.material_name,
                synthesis_date=s.synthesis_date,
                status=s.status,
                conditions=s.conditions,
                metadata=s.meta,
                notes=s.notes,
                runs=by_sample[s.id],
            )
            for s in samples
        ],
        test_types={
            t.code: TypeInfo(t.name_fa, t.metadata_schema)
            for t in await test_type_repository.list_all(session)
        },
    )
