import os
from collections.abc import AsyncIterator

import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import app.models as _app_models  # noqa: F401
from app.core.config import get_settings
from app.core.db.base import Base
from app.main import create_app

_DUMMY_DB = "postgresql+psycopg://postgres:postgres@localhost:5432/tindahan_test"


def _test_database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        raise RuntimeError("TEST_DATABASE_URL is not set")
    return url


async def _truncate_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("TRUNCATE TABLE order_items, orders, items"),
        )


async def _prepare_database(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _truncate_tables(engine)


@pytest.fixture(scope="session", autouse=True)
def _test_env() -> None:
    os.environ["ENV"] = "test"
    os.environ["JWT_SECRET"] = "test-secret-not-for-production"
    os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'
    os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or _DUMMY_DB
    get_settings.cache_clear()  # if get_settings is @lru_cache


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


@pytest.fixture
async def clean_db() -> AsyncIterator[None]:
    url = _test_database_url()
    engine = create_async_engine(url)
    try:
        await _prepare_database(engine)
        yield
        await _truncate_tables(engine)
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    url = _test_database_url()
    engine = create_async_engine(url)
    try:
        await _prepare_database(engine)
        sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with sessionmaker() as session:
            yield session
        await _truncate_tables(engine)
    finally:
        await engine.dispose()
