import argparse
import asyncio
import getpass

from pydantic import EmailStr, TypeAdapter
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.modules.auth.exceptions import UserAlreadyExists
from app.modules.auth.models import UserRole
from app.modules.auth.service import AuthService

MIN_PASSWORD_LENGTH = 8

_email_adapter = TypeAdapter(EmailStr)


async def _create_user(email: str, password: str, role: UserRole) -> None:
    settings = get_settings()
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
    )
    try:
        sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with sessionmaker() as session:
            service = AuthService(session)
            user = await service.create_user(
                email=email,
                password=password,
                role=role,
            )
            print(f"created {user.role} {user.email}")
    finally:
        await engine.dispose()


def _prompt_password() -> str:
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(
            f"password must be at least {MIN_PASSWORD_LENGTH} characters",
        )
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("passwords do not match")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_owner = subparsers.add_parser(
        "create-owner",
        help="create the shop owner account",
    )
    create_owner.add_argument("--email", required=True)

    args = parser.parse_args()

    if args.command == "create-owner":
        email = str(_email_adapter.validate_python(args.email))
        password = _prompt_password()
        try:
            asyncio.run(_create_user(email, password, UserRole.OWNER))
        except UserAlreadyExists as e:
            raise SystemExit(str(e)) from e


if __name__ == "__main__":
    main()
