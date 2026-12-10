"""SPEC §6.2 — dual-mode routing isolation under USE_MOCK_AI.

Page-beat mapping (PICTURE_BOOK):
  Narrative Architect emits ``target_pages`` outline chapters where each
  ``chapter_index`` is one page beat (page_range ``Page N``). Chapter Writer
  produces ≤60 words per page beat; Pedagogy attaches ``parent_prompt``.
  Interior illustrations (1 per page) are Milestone 3 / Agent 6 — Case 1 still
  locks the character anchor and asserts one illustration per chapter after
  anchor confirm so the dual-mode routing contract stays end-to-end under Mock.
"""

from __future__ import annotations

import re

import pytest

from app.schemas import JobState

_VOCAB_TAG_RE = re.compile(r"</?vocab[^>]*>", re.IGNORECASE)


def _word_count(text: str) -> int:
    clean = _VOCAB_TAG_RE.sub("", text)
    return len(clean.split())


@pytest.mark.asyncio
async def test_case1_picture_book_routing(api_client):
    """6yo / Lexile 250L / space bear / 6 pages → PICTURE_BOOK, ≤60 words, art."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "preschool",
            "proficiency_system": "LEXILE",
            "proficiency_value": "250L",
            "learning_goal": "space courage",
            "character_profile": "太空小熊 — a soft space bear",
            "art_style": "watercolor storybook",
            "target_pages": 6,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["state"] == JobState.AWAITING_OUTLINE_CONFIRM.value
    assert body["config"]["render_mode"] == "PICTURE_BOOK"
    job_id = body["job_id"]

    # HITL: get / update outline without advancing
    outline_resp = await client.get(f"/api/books/{job_id}/outline")
    assert outline_resp.status_code == 200
    outline = outline_resp.json()
    assert len(outline["chapters"]) == 6
    # Each chapter is one page beat
    for ch in outline["chapters"]:
        assert ch["page_range"].startswith("Page")

    outline["subtitle"] = "Edited bedtime courage tale"
    updated = await client.put(f"/api/books/{job_id}/outline", json=outline)
    assert updated.status_code == 200
    assert updated.json()["state"] == JobState.AWAITING_OUTLINE_CONFIRM.value
    assert updated.json()["outline"]["subtitle"] == "Edited bedtime courage tale"

    confirmed = await client.post(
        f"/api/books/{job_id}/outline/confirm",
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["state"] == JobState.AWAITING_ANCHOR_CONFIRM.value
    chapters = confirmed.json()["chapters"]
    assert len(chapters) == 6
    for ch in chapters:
        assert ch["status"] == "APPROVED"
        for para in ch["paragraphs"]:
            assert _word_count(para) <= 60
        assert ch.get("parent_prompt")  # PICTURE_BOOK pedagogy

    locked = await client.post(
        f"/api/books/{job_id}/anchor/confirm",
        json={"confirmed": True},
    )
    assert locked.status_code == 200
    payload = await client.get(f"/api/books/{job_id}/payload")
    assert payload.status_code == 200
    illustrations = payload.json()["illustrations"]
    # Every page/chapter should have at least one illustration
    chapter_indexes = {c["chapter_index"] for c in chapters}
    illus_chapters = {i["chapter_index"] for i in illustrations}
    assert chapter_indexes <= illus_chapters


@pytest.mark.asyncio
async def test_case2_graded_reader_routing(api_client):
    """High school / CEFR B2 / IELTS / AI ethics / 8 pages → GRADED_READER pedagogy."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "high_school",
            "proficiency_system": "CEFR",
            "proficiency_value": "B2",
            "learning_goal": "雅思备考 · 人工智能伦理",
            "character_profile": "Luna — curious observatory apprentice",
            "art_style": "editorial flat illustration",
            "target_pages": 8,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["state"] == JobState.AWAITING_OUTLINE_CONFIRM.value
    assert body["config"]["render_mode"] == "GRADED_READER"
    job_id = body["job_id"]

    confirmed = await client.post(
        f"/api/books/{job_id}/outline/confirm",
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200
    chapters = confirmed.json()["chapters"]
    assert chapters
    assert all(c["status"] == "APPROVED" for c in chapters)
    for ch in chapters:
        assert ch["annotations"], f"chapter {ch['chapter_index']} missing annotations"
        assert ch["grammar_notes"], f"chapter {ch['chapter_index']} missing grammar_notes"
        assert ch["quizzes"], f"chapter {ch['chapter_index']} missing quizzes"
