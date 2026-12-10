"""Ensure backend package root is importable during pytest."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture
async def api_client(tmp_path, monkeypatch):
    """Isolated FastAPI + SQLite client for async route tests."""
    db_path = tmp_path / "test.db"
    books_dir = tmp_path / "books"
    books_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("USE_MOCK_AI", "true")
    monkeypatch.setenv("PUBLIC_BOOKS_DIR", str(books_dir))
    # PDF tests must use backend print HTML (do not latch onto a local Next stub).
    monkeypatch.setenv("OMNIBOOK_FORCE_BACKEND_PRINT", "1")

    from app import config as config_mod
    from app import db as db_mod
    from app.db import init_db
    from app.main import create_app
    from app.nlp import wordbanks as wordbanks_mod

    config_mod.get_settings.cache_clear()
    # Wordbanks may be edited between test runs; drop LRU caches.
    for name in dir(wordbanks_mod):
        fn = getattr(wordbanks_mod, name)
        if callable(fn) and hasattr(fn, "cache_clear"):
            fn.cache_clear()

    settings = config_mod.get_settings()
    db_mod.engine = create_async_engine(settings.database_url, echo=False)
    db_mod.SessionLocal = async_sessionmaker(db_mod.engine, expire_on_commit=False)

    app = create_app()
    await init_db()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def client(api_client):
    """Alias used by pipeline-order / older tests that request ``client``."""
    return api_client
