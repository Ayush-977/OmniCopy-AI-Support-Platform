import asyncio

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserRegister


async def create_user(user: UserRegister, db: AsyncSession) -> User:
    email = user.email.strip().lower()

    result = await db.execute(select(User).where(User.email == email))
    if result.scalar_one_or_none():
        raise ValueError("Email already registered")

    db_user = User(
        name=user.name.strip(),
        email=email,
        password_hash=await asyncio.to_thread(hash_password, user.password),
        role="CUSTOMER",
    )
    db.add(db_user)

    try:
        await db.commit()
        await db.refresh(db_user)
    except IntegrityError as exc:
        await db.rollback()
        raise ValueError("Email already registered") from exc

    return db_user


async def authenticate_user(
    email: str,
    password: str,
    db: AsyncSession,
) -> User | None:
    result = await db.execute(select(User).where(User.email == email.strip().lower()))
    user = result.scalar_one_or_none()

    if user is None or not await asyncio.to_thread(
        verify_password, password, user.password_hash
    ):
        return None

    return user
