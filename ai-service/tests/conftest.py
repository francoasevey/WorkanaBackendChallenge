"""Fixtures de test. Todo corre con LLM_PROVIDER=mock y VECTOR_STORE=mock (sin API keys).

La DB de test usa el mismo Postgres del compose, con un engine NullPool propio (evita reuso
de conexiones entre event loops de pytest-asyncio) y `get_db` override. Las tablas se crean
con create_all (idempotente); no se depende de Alembic para los tests.
"""
import os

# Defaults de modo mock por si se corre fuera del compose (no pisa lo que ya venga del entorno).
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("VECTOR_STORE", "mock")
os.environ.setdefault(
    "DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/ai_docs"
)

import httpx
import pytest_asyncio
from httpx import ASGITransport
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.db.models  # noqa: F401  registra los modelos en Base.metadata
from app.db.base import Base
from app.db.session import get_db, to_async_url
from app.main import app
from app.core.config import settings


@pytest_asyncio.fixture
async def db_sessionmaker():
    engine = create_async_engine(to_async_url(settings.database_url), poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    yield maker
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_sessionmaker):
    async def override_get_db():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def session(db_sessionmaker):
    """Sesión directa para aserciones de persistencia."""
    async with db_sessionmaker() as s:
        yield s
