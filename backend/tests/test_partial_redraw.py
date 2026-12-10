"""SPEC §6.5 — partial illustration redraw isolation.

Regenerating page 2 must change only that page's file hash; page 1 and the
character anchor hashes stay identical.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.schemas import JobState


def _file_sha256(path: str | Path) -> str:
    data = Path(path).read_bytes()
    return hashlib.sha256(data).hexdigest()


@pytest.mark.asyncio
async def test_partial_redraw_isolates_page_hashes(api_client):
    """Redraw page 2 → only page 2 hash changes; page 1 + anchor intact."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "preschool",
            "proficiency_system": "LEXILE",
            "proficiency_value": "250L",
            "learning_goal": "courage bedtime",
            "character_profile": "Space Bear — soft navy astronaut suit",
            "art_style": "watercolor storybook",
            "target_pages": 6,
        },
    )
    assert created.status_code == 201, created.text
    job_id = created.json()["job_id"]

    confirmed = await client.post(
        f"/api/books/{job_id}/outline/confirm",
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["state"] == JobState.AWAITING_ANCHOR_CONFIRM.value

    locked = await client.post(
        f"/api/books/{job_id}/anchor/confirm",
        json={"confirmed": True},
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["state"] == JobState.INTERACTIVE_PREVIEW_EDIT.value

    payload = await client.get(f"/api/books/{job_id}/payload")
    assert payload.status_code == 200
    body = payload.json()
    anchor_path = body["character_anchor_path"]
    assert anchor_path and Path(anchor_path).is_file()
    illustrations = body["illustrations"]
    assert len(illustrations) >= 2

    by_page = {i["page_number"]: i for i in illustrations}
    assert 1 in by_page and 2 in by_page

    page1_path = by_page[1]["image_local_path"]
    page2_path = by_page[2]["image_local_path"]
    page1_before = _file_sha256(page1_path)
    page2_before = _file_sha256(page2_path)
    anchor_before = _file_sha256(anchor_path)

    # Optional third page if present
    page3_before = None
    page3_path = None
    if 3 in by_page:
        page3_path = by_page[3]["image_local_path"]
        page3_before = _file_sha256(page3_path)

    redrawn = await client.post(
        f"/api/books/{job_id}/illustrations/redraw",
        json={
            "page_number": 2,
            "prompt_override": (
                "Watercolor storybook redraw of page 2: Space Bear takes one "
                "brave step toward a friendly blinking star, soft night sky, "
                "consistent character, no text --ar 16:9"
            ),
        },
    )
    assert redrawn.status_code == 200, redrawn.text
    after = redrawn.json()
    assert after["state"] == JobState.INTERACTIVE_PREVIEW_EDIT.value
    assert after["character_anchor_path"] == anchor_path

    after_by_page = {i["page_number"]: i for i in after["illustrations"]}
    assert after_by_page[1]["image_local_path"] == page1_path
    assert after_by_page[2]["asset_id"] == by_page[2]["asset_id"]

    assert _file_sha256(page1_path) == page1_before
    assert _file_sha256(anchor_path) == anchor_before
    assert _file_sha256(after_by_page[2]["image_local_path"]) != page2_before

    if page3_before is not None and page3_path is not None:
        assert _file_sha256(page3_path) == page3_before
        assert after_by_page[3]["image_local_path"] == page3_path
