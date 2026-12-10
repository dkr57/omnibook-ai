"""Milestone 1–2 smoke: imports, schema contracts, mock pipeline + HITL pauses."""

import pytest

from app.schemas import (
    PIPELINE_ORDER,
    BookConfig,
    BookOutline,
    ChapterContent,
    ChapterOutline,
    IllustrationAsset,
    JobState,
    PedagogyData,
    QAReport,
    QuizQuestion,
    WordAnnotation,
)


def test_pipeline_order_matches_spec():
    assert [s.value for s in PIPELINE_ORDER] == [
        "ONBOARDING_Q&A",
        "OUTLINE_GENERATION",
        "AWAITING_OUTLINE_CONFIRM",
        "TEXT_GENERATION_LOOP",
        "CHARACTER_ANCHOR_GEN",
        "AWAITING_ANCHOR_CONFIRM",
        "ILLUSTRATION_BATCH_GEN",
        "INTERACTIVE_PREVIEW_EDIT",
        "PDF_COMPILATION",
    ]


def test_spec_schemas_construct():
    cfg = BookConfig(
        job_id="j1",
        target_audience="preschool",
        render_mode="PICTURE_BOOK",
        proficiency_system="LEXILE",
        proficiency_value="250L",
        learning_goal="courage",
        character_profile="a brave bear",
        art_style="watercolor",
        target_pages=6,
    )
    assert cfg.render_mode == "PICTURE_BOOK"

    outline = BookOutline(
        book_title="T",
        subtitle="S",
        cover_prompt="c",
        character_sheet_prompt="cs",
        chapters=[
            ChapterOutline(
                chapter_index=1,
                title="One",
                page_range="Page 1-2",
                summary="start",
                key_vocabulary=["brave"],
                visual_scene_brief="forest",
            )
        ],
    )
    assert len(outline.chapters) == 1

    chapter = ChapterContent(
        chapter_index=1,
        title="One",
        paragraphs=["Hello."],
        calculated_lexile=200,
        cefr_match_rate=0.9,
        annotations=[
            WordAnnotation(
                word="brave",
                phonetic="/breɪv/",
                pos="adj.",
                definition_cn="勇敢的",
                context_sentence="Be brave.",
                level_tag="TARGET",
            )
        ],
        grammar_notes=[],
        quizzes=[
            QuizQuestion(
                question="Q?",
                options=["A", "B"],
                correct_index=0,
                explanation="because",
            )
        ],
        parent_prompt="What would you do?",
        status="APPROVED",
    )
    assert chapter.status == "APPROVED"

    asset = IllustrationAsset(
        asset_id="a1",
        chapter_index=1,
        page_number=1,
        prompt_used="p",
        image_local_path="/tmp/x.png",
        vision_qa_passed=True,
        vision_qa_feedback="ok",
    )
    assert asset.vision_qa_passed

    report = QAReport(passed=False, lexile=1200, out_of_level_words=["ephemeral"])
    assert not report.passed
    ped = PedagogyData(parent_prompt="hi")
    assert ped.parent_prompt == "hi"


def test_use_mock_ai_default():
    from app.config import get_settings

    get_settings.cache_clear()
    assert get_settings().use_mock_ai is True


def test_canonical_import_paths():
    from app.rate_limiter import RateLimiter, default_rate_limiter
    from app.services.rate_limiter import RateLimiter as RL2
    from app.gateway.rate_limiter import RateLimiter as RL3
    from app import state_machine as sm

    assert RateLimiter is RL2 is RL3
    assert default_rate_limiter.interval_sec > 0
    assert hasattr(sm, "confirm_outline")
    assert hasattr(sm, "assert_text_first_gate")


@pytest.mark.asyncio
async def test_api_smoke_hitl_and_text_first(api_client):
    client = api_client

    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    created = await client.post("/api/books")
    assert created.status_code == 201
    job_id = created.json()["job_id"]
    assert created.json()["state"] == JobState.ONBOARDING_QA.value

    onboarding = await client.post(
        f"/api/books/{job_id}/onboarding",
        json={
            "target_audience": "preschool",
            "proficiency_system": "LEXILE",
            "proficiency_value": "250L",
            "learning_goal": "bedtime courage",
            "character_profile": "a small space bear",
            "art_style": "watercolor storybook",
            "target_pages": 6,
        },
    )
    assert onboarding.status_code == 200
    # Human-in-the-loop breakpoint #1
    assert onboarding.json()["state"] == JobState.AWAITING_OUTLINE_CONFIRM.value
    assert onboarding.json()["config"]["render_mode"] == "PICTURE_BOOK"
    assert onboarding.json()["outline"] is not None
    assert len(onboarding.json()["outline"]["chapters"]) == 6

    confirmed = await client.post(
        f"/api/books/{job_id}/outline/confirm",
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200
    # Text loop completes under MOCK → pause at anchor confirm (HITL #2)
    assert confirmed.json()["state"] == JobState.AWAITING_ANCHOR_CONFIRM.value
    chapters = confirmed.json()["chapters"]
    assert chapters
    assert all(c["status"] == "APPROVED" for c in chapters)
    assert confirmed.json()["character_anchor_path"]

    # Still no interior illustrations until anchor is locked
    payload = await client.get(f"/api/books/{job_id}/payload")
    assert payload.status_code == 200
    assert payload.json()["illustrations"] == []

    events = await client.get(f"/api/books/{job_id}/events")
    assert events.status_code == 200
    event_types = [e["event_type"] for e in events.json()]
    assert "text_approved" in event_types
    assert "illustration_batch_started" not in event_types

    locked = await client.post(
        f"/api/books/{job_id}/anchor/confirm",
        json={"confirmed": True},
    )
    assert locked.status_code == 200
    assert locked.json()["state"] == JobState.INTERACTIVE_PREVIEW_EDIT.value

    payload2 = await client.get(f"/api/books/{job_id}/payload")
    assert payload2.json()["illustrations"]
    # text_approved must precede illustration_batch_started
    events2 = await client.get(f"/api/books/{job_id}/events")
    et = events2.json()
    approved_at = next(e["created_at"] for e in et if e["event_type"] == "text_approved")
    illus_at = next(
        e["created_at"] for e in et if e["event_type"] == "illustration_batch_started"
    )
    assert approved_at <= illus_at


@pytest.mark.asyncio
async def test_text_first_gate_blocks_illustration():
    """Cannot enter CHARACTER_ANCHOR_GEN without APPROVED chapters."""
    from app.services.state_machine import (
        TextFirstViolationError,
        assert_text_first_gate,
        chapters_all_approved,
    )

    assert not chapters_all_approved([])
    with pytest.raises(TextFirstViolationError):
        assert_text_first_gate(JobState.CHARACTER_ANCHOR_GEN, [])
