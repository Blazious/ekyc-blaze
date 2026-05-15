from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

# Load environment variables from .env files in common locations
env_path = Path(__file__).resolve().parents[2] / "orchestrator" / ".env"
load_dotenv(env_path)

def _get_database_url() -> str:
    # Prefer explicit env var so different environments (dev/staging/prod) work without code changes.
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return db_url

    # Fallback is only here to make local development less painful; set DATABASE_URL for real deployments.
    return "postgresql+asyncpg://postgres:postgres@localhost:5432/kyc"


DATABASE_URL: str = _get_database_url()

# Async engine using asyncpg driver.
engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    future=True,
    pool_pre_ping=True,
)

# Async session factory.
async_session_factory = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    """
    Dependency-friendly async session generator.

    Usage:
        async with get_session() as session:
            ...
    """
    async with async_session_factory() as session:
        yield session

