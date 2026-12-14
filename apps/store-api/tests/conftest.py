import os
from collections.abc import AsyncIterator

import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import create_app

_DUMMY_DB = "postgresql+psycopg://postgres:postgres@localhost:5432/tindahan_test"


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
