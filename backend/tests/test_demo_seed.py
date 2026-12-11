"""Auto-seed demo books survive Render free-tier restarts."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import BookJob
from app.services.demo_seed import DEMO_GRADED_ID, DEMO_PICTURE_ID, seed_demo_books


@pytest.mark.asyncio
async def test_seed_demo_books_idempotent(api_client):
    # Use fixture-rebound SessionLocal (not a stale import from collection time).
    from app import db as db_mod

    async with db_mod.SessionLocal() as session:
        await seed_demo_books(session)
        await seed_demo_books(session)  # second pass must not explode

        result = await session.execute(
            select(BookJob).where(BookJob.id.in_([DEMO_PICTURE_ID, DEMO_GRADED_ID]))
        )
        jobs = {j.id: j for j in result.scalars().all()}

    assert DEMO_PICTURE_ID in jobs
    assert DEMO_GRADED_ID in jobs
    assert jobs[DEMO_PICTURE_ID].state == "INTERACTIVE_PREVIEW_EDIT"
    assert jobs[DEMO_GRADED_ID].state == "INTERACTIVE_PREVIEW_EDIT"
    assert jobs[DEMO_PICTURE_ID].chapters_json
    assert jobs[DEMO_GRADED_ID].illustrations_json

    pic = await api_client.get(f"/api/books/{DEMO_PICTURE_ID}/payload")
    grd = await api_client.get(f"/api/books/{DEMO_GRADED_ID}/payload")
    assert pic.status_code == 200
    assert grd.status_code == 200
    assert pic.json()["config"]["render_mode"] == "PICTURE_BOOK"
    assert grd.json()["config"]["render_mode"] == "GRADED_READER"
    assert len(pic.json()["illustrations"]) >= 1
    assert len(grd.json()["chapters"]) >= 1
