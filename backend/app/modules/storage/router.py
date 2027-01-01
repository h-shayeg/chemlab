from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.deps import GateDep, WorkspaceCtxDep
from app.core.pagination import Page
from app.core.uow import UowDep
from app.modules.storage import preview, service
from app.modules.storage.provider import (
    StorageProvider,
    get_optional_storage,
    get_storage,
)
from app.modules.storage.schemas import (
    AssignIn,
    DownloadOut,
    FileOut,
    PresignIn,
    PresignOut,
    PreviewOut,
)

router = APIRouter(prefix="/w/{ws}/files", tags=["files"], dependencies=[GateDep])
inbox_router = APIRouter(prefix="/w/{ws}", tags=["files"], dependencies=[GateDep])

StorageDep = Annotated[StorageProvider, Depends(get_storage)]
OptionalStorageDep = Annotated[StorageProvider | None, Depends(get_optional_storage)]


@router.post("/presign", status_code=201, response_model=PresignOut)
async def presign(
    data: PresignIn,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: StorageDep,
) -> PresignOut:
    return await service.presign(uow, ctx, storage, data)


@router.post("/{file_id}/confirm", response_model=FileOut)
async def confirm(
    file_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: StorageDep,
) -> FileOut:
    return await service.confirm(uow, ctx, storage, file_id)


@router.get("/{file_id}/download", response_model=DownloadOut)
async def download(
    file_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: StorageDep,
) -> DownloadOut:
    return await service.download(uow, ctx, storage, file_id)


@router.get("/{file_id}/preview", response_model=PreviewOut)
async def file_preview(
    file_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> PreviewOut:
    return await preview.get_preview(uow, ctx, file_id)


@router.delete("/{file_id}", status_code=204, response_class=Response)
async def delete_file(
    file_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: StorageDep,
) -> Response:
    await service.delete_file(uow, ctx, storage, file_id)
    return Response(status_code=204)


@router.get("", response_model=Page[FileOut])
async def list_files(
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: OptionalStorageDep,
    sample_id: UUID | None = None,
    test_run_id: UUID | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[FileOut]:
    return await service.list_files(
        uow,
        ctx,
        storage,
        sample_id=sample_id,
        test_run_id=test_run_id,
        limit=limit,
        cursor=cursor,
    )


@router.post("/{file_id}/assign", response_model=FileOut)
async def assign(
    file_id: UUID,
    data: AssignIn,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> FileOut:
    return await service.attach(
        uow, ctx, file_id, sample_id=data.sample_id, test_run_id=data.test_run_id
    )


@inbox_router.get("/inbox", response_model=Page[FileOut])
async def list_inbox(
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: OptionalStorageDep,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[FileOut]:
    return await service.list_inbox(uow, ctx, storage, limit=limit, cursor=cursor)
