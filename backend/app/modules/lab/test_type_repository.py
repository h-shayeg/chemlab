from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.lab.models import TestType


async def list_active(session: AsyncSession) -> Sequence[TestType]:
    stmt = (
        select(TestType)
        .where(TestType.is_active.is_(True))
        .order_by(TestType.sort_order, TestType.code)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all(session: AsyncSession) -> Sequence[TestType]:
    """Also the retired types: old runs still use them."""
    return (await session.scalars(select(TestType))).all()


async def get_active(session: AsyncSession, code: str) -> TestType | None:
    stmt = select(TestType).where(
        TestType.code == code,
        TestType.is_active.is_(True),
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get(session: AsyncSession, code: str) -> TestType | None:
    stmt = select(TestType).where(TestType.code == code)
    return await session.scalar(stmt)
