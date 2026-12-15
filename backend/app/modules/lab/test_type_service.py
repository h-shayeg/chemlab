from app.core.uow import UnitOfWork
from app.modules.lab import test_type_repository
from app.modules.lab.schemas import TestTypeOut


async def list_test_types(uow: UnitOfWork) -> list[TestTypeOut]:
    rows = await test_type_repository.list_active(uow.session)
    return [TestTypeOut.model_validate(row) for row in rows]
