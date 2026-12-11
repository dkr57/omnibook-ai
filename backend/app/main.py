"""OmniBook AI FastAPI entrypoint — single clear app factory.

Run: ``uvicorn app.main:app --reload --app-dir backend`` (from project root)
or ``uvicorn app.main:app --reload`` from ``backend/``.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.services.demo_seed import seed_demo_books

# Local defaults; production adds CORS_ORIGINS (comma-separated) from env.
_DEFAULT_CORS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def _cors_origins() -> list[str]:
    extra = os.getenv("CORS_ORIGINS", "").strip()
    origins = list(_DEFAULT_CORS)
    if extra:
        origins.extend(o.strip() for o in extra.split(",") if o.strip())
    # Deduplicate, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for o in origins:
        if o not in seen:
            seen.add(o)
            out.append(o)
    return out


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema + demo books on startup (idempotent)."""
    await init_db()
    async with SessionLocal() as session:
        await seed_demo_books(session)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="OmniBook AI",
        description="定制阅读本生成器 — cloud-gateway FastAPI backend",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_origin_regex=r"https://.*\.onrender\.com",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings  # type: ignore[attr-defined]
    app.include_router(router)

    # Print-ready assets: images + output.pdf under public/books/{job_id}/
    books_root = Path(settings.public_books_dir)
    books_root.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/books",
        StaticFiles(directory=str(books_root)),
        name="books",
    )
    return app


app = create_app()
