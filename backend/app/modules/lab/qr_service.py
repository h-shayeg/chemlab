from typing import Literal
from uuid import UUID

from app.core.config import get_settings
from app.core.context import Role, WorkspaceCtx
from app.core.errors import NotConfigured, NotFound
from app.core.logging import get_logger
from app.core.security import LabelClaims, create_label_token, decode_label_token
from app.core.uow import UnitOfWork
from app.modules.lab import qr, sample_repository
from app.modules.lab.models import Sample
from app.modules.lab.schemas import LabelLinkOut, QrTargetOut
from app.modules.workspaces import service as workspaces_service

ImageFormat = Literal["svg", "png"]


def _link(sample: Sample) -> str:
    username = get_settings().bot_username
    if not username:
        get_logger().error("qr_not_configured", setting="TELEGRAM_BOT_USERNAME")
        raise NotConfigured("QR codes are not configured")
    return qr.sample_link(username, sample.qr_token)


async def _get_sample(uow: UnitOfWork, ctx: WorkspaceCtx, sample_id: UUID) -> Sample:
    ctx.require(Role.viewer)
    sample = await sample_repository.get(uow.session, ctx.workspace_id, sample_id)
    if sample is None:
        raise NotFound("Sample not found")
    return sample


async def resolve(uow: UnitOfWork, user_id: UUID, qr_token: str) -> QrTargetOut:
    sample = await sample_repository.find_by_qr_token(uow.session, qr_token)
    if sample is not None:
        try:
            await workspaces_service.load_ctx(uow, sample.workspace_id, user_id)
        except NotFound:
            sample = None
    # One answer for "no such code" and "not your workspace", so codes reveal nothing.
    if sample is None:
        raise NotFound("Sample not found")
    return QrTargetOut(workspace_id=sample.workspace_id, sample_id=sample.id)


async def image(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    sample_id: UUID,
    fmt: ImageFormat,
) -> tuple[bytes, str]:
    link = _link(await _get_sample(uow, ctx, sample_id))
    if fmt == "png":
        return qr.png(link), "image/png"
    return qr.svg(link).encode(), "image/svg+xml"


async def label_link(uow: UnitOfWork, ctx: WorkspaceCtx, sample_id: UUID) -> LabelLinkOut:
    sample = await _get_sample(uow, ctx, sample_id)
    _link(sample)  # fail here, in the app, rather than on the page in the browser
    token = create_label_token(LabelClaims(ctx.user_id, ctx.workspace_id, sample.id))
    return LabelLinkOut(path=f"/api/v1/labels?t={token}")


async def label_page(uow: UnitOfWork, token: str) -> str:
    claims = decode_label_token(token)
    # Membership is checked again: the link may outlive it.
    ctx = await workspaces_service.load_ctx(uow, claims.workspace_id, claims.user_id)
    sample = await _get_sample(uow, ctx, claims.sample_id)
    return qr.label_page(
        code=sample.code,
        material_name=sample.material_name,
        synthesis_date=sample.synthesis_date,
        link=_link(sample),
    )
