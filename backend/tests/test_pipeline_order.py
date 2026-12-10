"""Text-first pipeline order (SPEC §6.3) — APPROVED before illustration.

Uses USE_MOCK_AI and SQLite event timestamps. Asserts last text APPROVED
event strictly precedes any illustration_batch_started timestamp.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from app.schemas import JobState


def _parse_ts(value: str) -> datetime:
    # Handle both "Z" and offset forms from isoformat()
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@pytest.mark.asyncio
async def test_text_approved_before_illustration_start(api_client):
    """Last text APPROVED event must precede illustration_batch_started."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "high_school",
            "proficiency_system": "CEFR",
            "proficiency_value": "B2",
            "learning_goal": "IELTS reading practice",
            "character_profile": "Maya - curious science journalist",
            "art_style": "clean editorial line art",
            "target_pages": 8,
        },
    )
    assert created.status_code == 201, created.text
    job_id = created.json()["job_id"]

    confirmed = await client.post(
        f"/api/books/{job_id}/confirm-outline",
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200, confirmed.text
    state = confirmed.json()["state"]

    # Mock Agents 3–5 should APPROVE and reach anchor confirm.
    assert state == JobState.AWAITING_ANCHOR_CONFIRM.value, state
    assert confirmed.json()["character_anchor_path"]
    assert Path(confirmed.json()["character_anchor_path"]).is_file()

    # HITL regenerate keeps text-first; still no illustration_batch_started yet.
    regen = await client.post(f"/api/books/{job_id}/anchor/regenerate")
    assert regen.status_code == 200, regen.text
    assert regen.json()["state"] == JobState.AWAITING_ANCHOR_CONFIRM.value
    assert regen.json()["character_anchor_path"]

    events_before = await client.get(f"/api/books/{job_id}/events")
    types_before = {e["event_type"] for e in events_before.json()}
    assert "text_approved" in types_before
    assert "illustration_batch_started" not in types_before

    locked = await client.post(
        f"/api/books/{job_id}/anchor/confirm",
        json={"confirmed": True},
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["state"] == JobState.INTERACTIVE_PREVIEW_EDIT.value

    events_resp = await client.get(f"/api/books/{job_id}/events")
    assert events_resp.status_code == 200
    events = events_resp.json()
    by_type = {e["event_type"]: e for e in events}

    assert "text_approved" in by_type, [e["event_type"] for e in events]
    assert "illustration_batch_started" in by_type, [e["event_type"] for e in events]
    assert "character_anchor_gen_started" in by_type

    text_ts = _parse_ts(by_type["text_approved"]["created_at"])
    illus_ts = _parse_ts(by_type["illustration_batch_started"]["created_at"])
    anchor_ts = _parse_ts(by_type["character_anchor_gen_started"]["created_at"])
    assert text_ts <= anchor_ts <= illus_ts, (
        f"Text-first violation: text_approved={text_ts}, "
        f"character_anchor_gen_started={anchor_ts}, "
        f"illustration_batch_started={illus_ts}"
    )

    payload = await client.get(f"/api/books/{job_id}/payload")
    assert payload.status_code == 200
    illustrations = payload.json()["illustrations"]
    assert illustrations
    assert all(i["vision_qa_passed"] for i in illustrations)
    for asset in illustrations:
        assert Path(asset["image_local_path"]).is_file()
        assert "images" in asset["image_local_path"]


@pytest.mark.asyncio
async def test_illustration_api_refuses_before_text_approved(api_client):
    """Illustration generate must 409 while still awaiting outline / text."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "preschool",
            "proficiency_system": "LEXILE",
            "proficiency_value": "250L",
            "learning_goal": "courage",
            "character_profile": "a small space bear",
            "art_style": "watercolor",
            "target_pages": 6,
        },
    )
    job_id = created.json()["job_id"]
    assert created.json()["state"] == JobState.AWAITING_OUTLINE_CONFIRM.value

    refused = await client.post(f"/api/books/{job_id}/illustrations/generate")
    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert "Text-first" in detail or "APPROVED" in detail or "Illegal" in detail

    # Anchor regenerate also refuses before text lock
    regen = await client.post(f"/api/books/{job_id}/anchor/regenerate")
    assert regen.status_code == 409
