from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Response
from fastapi.responses import HTMLResponse

from app.api.deps import WorkspaceCtxDep
from app.core.errors import DomainError
from app.core.gate import GateDep
from app.core.security import CurrentUserDep
from app.core.uow import UowDep
from app.modules.lab import qr, qr_service
from app.modules.lab.schemas import LabelLinkOut, QrTargetOut

qr_router = APIRouter(tags=["qr"], dependencies=[GateDep])
# No session here: the signed token in the URL is the credential.
label_router = APIRouter(tags=["qr"])

_PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'"
    ),
}


@qr_router.get("/qr/{qr_token}", response_model=QrTargetOut)
async def resolve_qr(
    qr_token: Annotated[str, Path(pattern=r"^[A-Z2-7]{12}$")],
    user: CurrentUserDep,
    uow: UowDep,
) -> QrTargetOut:
    return await qr_service.resolve(uow, user.user_id, qr_token)


@qr_router.get(
    "/w/{ws}/samples/{sample_id}/qr",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}, "image/png": {}}}},
)
async def sample_qr(
    sample_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
    format: qr_service.ImageFormat = "svg",
) -> Response:
    content, media_type = await qr_service.image(uow, ctx, sample_id, format)
    return Response(content, media_type=media_type)


@qr_router.get("/w/{ws}/samples/{sample_id}/label-link", response_model=LabelLinkOut)
async def sample_label_link(
    sample_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> LabelLinkOut:
    return await qr_service.label_link(uow, ctx, sample_id)


@label_router.get("/labels", response_class=HTMLResponse)
async def label_page(t: str, uow: UowDep) -> HTMLResponse:
    try:
        content = await qr_service.label_page(uow, t)
    except DomainError as exc:
        message = "این لینک دیگر معتبر نیست. از داخل برنامه دوباره «چاپ برچسب» را بزنید."
        return HTMLResponse(
            qr.error_page(message), status_code=exc.status_code, headers=_PAGE_HEADERS
        )
    return HTMLResponse(content, headers=_PAGE_HEADERS)
