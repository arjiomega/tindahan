import os
from collections.abc import AsyncIterator, Iterator

import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import app.models as _app_models  # noqa: F401
from app.core.config import get_settings
from app.core.db.base import Base
from app.main import create_app
from app.modules.auth.models import UserRole
from app.modules.auth.service import AuthService

_DUMMY_DB = "postgresql+psycopg://postgres:postgres@localhost:5432/tindahan_test"

OWNER_EMAIL = "owner@example.com"
STAFF_EMAIL = "staff@example.com"
TEST_PASSWORD = "test-password-123"


def _test_database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        raise RuntimeError("TEST_DATABASE_URL is not set")
    return url


async def _truncate_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("TRUNCATE TABLE order_items, orders, items, users"),
        )


async def _create_user(
    email: str,
    password: str,
    role: UserRole,
) -> None:
    url = _test_database_url()
    engine = create_async_engine(url)
    try:
        sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with sessionmaker() as session:
            service = AuthService(session)
            await service.create_user(
                email=email,
                password=password,
                role=role,
            )
    finally:
        await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def _test_env() -> None:
    os.environ["ENV"] = "test"
    os.environ["JWT_SECRET"] = "test-secret-not-for-production-1234"
    os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'
    os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or _DUMMY_DB
    get_settings.cache_clear()  # if get_settings is @lru_cache


@pytest.fixture(scope="session", autouse=True)
def _test_db(_test_env: None) -> Iterator[None]:
    engine = create_engine(_test_database_url())
    try:
        Base.metadata.create_all(engine)
        yield
        with engine.begin() as conn:
            conn.execute(
                text("TRUNCATE TABLE order_items, orders, items, users"),
            )
    finally:
        engine.dispose()


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with LifespanManager(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as ac:
            yield ac


async def _login_headers(
    client: AsyncClient,
    email: str,
    password: str,
) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def owner_headers(
    client: AsyncClient,
    clean_db: None,
) -> dict[str, str]:
    await _create_user(OWNER_EMAIL, TEST_PASSWORD, UserRole.OWNER)
    return await _login_headers(client, OWNER_EMAIL, TEST_PASSWORD)


@pytest.fixture
async def staff_headers(
    client: AsyncClient,
    clean_db: None,
) -> dict[str, str]:
    await _create_user(STAFF_EMAIL, TEST_PASSWORD, UserRole.STAFF)
    return await _login_headers(client, STAFF_EMAIL, TEST_PASSWORD)


@pytest.fixture
async def clean_db() -> AsyncIterator[None]:
    engine = create_async_engine(_test_database_url())
    try:
        await _truncate_tables(engine)
        yield
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(_test_database_url())
    try:
        await _truncate_tables(engine)
        sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with sessionmaker() as session:
            yield session
    finally:
        await engine.dispose()
