from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings


def to_async_url(url: str) -> str:
    """Asegura el driver asyncpg. El .env trae `postgresql://` (forma estándar);
    SQLAlchemy async necesita `postgresql+asyncpg://`."""
    if url.startswith("postgresql+"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


engine = create_async_engine(
    to_async_url(settings.database_url), echo=False, pool_pre_ping=True
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency de FastAPI: una sesión por request, commit/rollback gestionado por el caller."""
    async with AsyncSessionLocal() as session:
        yield session
