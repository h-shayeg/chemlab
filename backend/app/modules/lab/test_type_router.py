from fastapi import APIRouter, Response

from app.core.security import CurrentUserDep
from app.core.uow import UowDep
from app.modules.lab import test_type_service
from app.modules.lab.schemas import TestTypeOut

router = APIRouter(tags=["test-types"])


@router.get("/test-types")
async def list_test_types(
    response: Response,
    _user: CurrentUserDep,
    uow: UowDep,
) -> list[TestTypeOut]:
    response.headers["Cache-Control"] = "private, max-age=3600"
    return await test_type_service.list_test_types(uow)
