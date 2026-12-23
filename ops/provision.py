import asyncio
import getpass

from app.core.database import AsyncSessionLocal, engine
from app.schemas.user import UserRegister
from app.services.auth_service import create_user


async def main():
    name = input("Display name: ")
    email = input("Email: ")
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords differ")
    try:
        async with AsyncSessionLocal() as db:
            u = await create_user(
                UserRegister(name=name, email=email, password=password), db
            )
            print("Created user", u.id)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
