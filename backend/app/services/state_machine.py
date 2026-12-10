"""Authoritative OmniBook job state machine (SPEC §4).

Canonical module: ``app.services.state_machine``
(``app.state_machine`` re-exports this for backward-compatible imports).

Pipeline order (text-first, then illustration):
  ONBOARDING_Q&A → OUTLINE_GENERATION → AWAITING_OUTLINE_CONFIRM
  → TEXT_GENERATION_LOOP → CHARACTER_ANCHOR_GEN → AWAITING_ANCHOR_CONFIRM
  → ILLUSTRATION_BATCH_GEN → INTERACTIVE_PREVIEW_EDIT → PDF_COMPILATION

Jobs + event timestamps persist to SQLite for ``test_pipeline_order``.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents import AgentHooks
from app.models import BookJob, ChapterRecord, JobEvent, utcnow
from app.config import get_settings
from app.nlp.rewrite import mock_simplify_text, safe_picture_book_paragraph
from app.schemas import (
    PIPELINE_ORDER,
    AnchorConfirmRequest,
    BlockRewriteRequest,
    BookConfig,
    BookOutline,
    BookPayload,
    ChapterContent,
    IllustrationAsset,
    IllustrationRedrawRequest,
    JobEventSchema,
    JobState,
    OnboardingAnswers,
    OutlineConfirmRequest,
)
from app.services.pdf_export import export_book_pdf
from app.services.print_html import expected_min_page_count

# Illustration / character-art states (SPEC text-first invariant)
ILLUSTRATION_STATES: frozenset[JobState] = frozenset(
    {
        JobState.CHARACTER_ANCHOR_GEN,
        JobState.AWAITING_ANCHOR_CONFIRM,
        JobState.ILLUSTRATION_BATCH_GEN,
    }
)


class InvalidTransitionError(ValueError):
    pass


class TextFirstViolationError(InvalidTransitionError):
    """Raised when illustration states are entered before all chapters APPROVED."""


class JobNotFoundError(LookupError):
    pass


def _state_index(state: JobState) -> int:
    return PIPELINE_ORDER.index(state)


def chapters_all_approved(chapters: list[ChapterContent]) -> bool:
    """SPEC §4 checkpoint: every ChapterContent.status must be APPROVED."""
    return bool(chapters) and all(c.status == "APPROVED" for c in chapters)


def can_transition(current: JobState, target: JobState) -> bool:
    """Allow forward steps, and the two human-in-the-loop rewind edges."""
    if current == target:
        return True
    # SPEC: outline edit → back to OUTLINE_GENERATION
    if (
        current == JobState.AWAITING_OUTLINE_CONFIRM
        and target == JobState.OUTLINE_GENERATION
    ):
        return True
    # SPEC: regenerate character sheet → back to CHARACTER_ANCHOR_GEN
    if (
        current == JobState.AWAITING_ANCHOR_CONFIRM
        and target == JobState.CHARACTER_ANCHOR_GEN
    ):
        return True
    return _state_index(target) == _state_index(current) + 1


def assert_text_first_gate(
    target: JobState, chapters: list[ChapterContent]
) -> None:
    """Block CHARACTER_ANCHOR_GEN / illustration states until text is locked."""
    if target in ILLUSTRATION_STATES and not chapters_all_approved(chapters):
        raise TextFirstViolationError(
            "Text-first invariant: all chapters must be APPROVED before "
            f"{target.value} (got {len(chapters)} chapter(s))"
        )


async def _log_event(
    session: AsyncSession,
    job: BookJob,
    event_type: str,
    message: str = "",
    state: Optional[JobState] = None,
) -> JobEvent:
    event = JobEvent(
        job_id=job.id,
        state=(state or JobState(job.state)).value,
        event_type=event_type,
        message=message,
        created_at=utcnow(),
    )
    session.add(event)
    return event


async def transition(
    session: AsyncSession,
    job: BookJob,
    target: JobState,
    *,
    event_type: str = "state_transition",
    message: str = "",
    chapters_override: list[ChapterContent] | None = None,
) -> BookJob:
    current = JobState(job.state)
    if not can_transition(current, target):
        raise InvalidTransitionError(
            f"Illegal transition {current.value} → {target.value}"
        )
    chapters = (
        chapters_override
        if chapters_override is not None
        else list_chapters(job)
    )
    assert_text_first_gate(target, chapters)
    job.state = target.value
    job.updated_at = utcnow()
    await _log_event(session, job, event_type, message or f"{current.value} → {target.value}")
    await session.commit()
    return await get_job(session, job.id)


async def create_job(session: AsyncSession) -> BookJob:
    job = BookJob(
        id=str(uuid.uuid4()),
        state=JobState.ONBOARDING_QA.value,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(job)
    await session.flush()
    await _log_event(
        session,
        job,
        event_type="job_created",
        message="Job created; awaiting onboarding Q&A",
        state=JobState.ONBOARDING_QA,
    )
    await session.commit()
    return await get_job(session, job.id)


async def create_book_from_onboarding(
    session: AsyncSession,
    answers: OnboardingAnswers,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    """POST /api/books: create job → Router BookConfig → mock outline gen."""
    job = await create_job(session)
    return await submit_onboarding(session, job.id, answers, hooks=hooks)


async def get_job(session: AsyncSession, job_id: str) -> BookJob:
    result = await session.execute(
        select(BookJob)
        .where(BookJob.id == job_id)
        .options(
            selectinload(BookJob.events),
            selectinload(BookJob.chapters),
        )
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise JobNotFoundError(job_id)
    return job


def _loads(raw: str | None) -> Any:
    if not raw:
        return None
    return json.loads(raw)


def _dumps(data: Any) -> str:
    if hasattr(data, "model_dump"):
        data = data.model_dump(mode="json")
    elif isinstance(data, list):
        data = [
            item.model_dump(mode="json") if hasattr(item, "model_dump") else item
            for item in data
        ]
    return json.dumps(data, ensure_ascii=False)


async def sync_chapter_records(
    session: AsyncSession,
    job: BookJob,
    chapters: list[ChapterContent] | list[dict[str, Any]],
) -> None:
    """Upsert normalized `chapters` rows alongside chapters_json blob."""
    existing = {
        row.chapter_index: row
        for row in (
            await session.execute(
                select(ChapterRecord).where(ChapterRecord.job_id == job.id)
            )
        ).scalars().all()
    }
    seen: set[int] = set()
    for raw in chapters:
        if isinstance(raw, ChapterContent):
            chapter = raw
        else:
            chapter = ChapterContent.model_validate(raw)
        seen.add(chapter.chapter_index)
        payload = _dumps(chapter)
        row = existing.get(chapter.chapter_index)
        if row is None:
            session.add(
                ChapterRecord(
                    job_id=job.id,
                    chapter_index=chapter.chapter_index,
                    title=chapter.title,
                    status=chapter.status,
                    content_json=payload,
                    created_at=utcnow(),
                    updated_at=utcnow(),
                )
            )
        else:
            row.title = chapter.title
            row.status = chapter.status
            row.content_json = payload
            row.updated_at = utcnow()
    for idx, row in existing.items():
        if idx not in seen:
            await session.delete(row)  # SQLAlchemy 2.0 AsyncSession


def heuristic_render_mode(
    answers: OnboardingAnswers,
) -> str:
    """Temporary dual-mode router until Agent 1 is implemented."""
    if answers.preferred_render_mode:
        return answers.preferred_render_mode
    if answers.target_audience in ("preschool", "primary"):
        return "PICTURE_BOOK"
    if answers.proficiency_system == "LEXILE":
        digits = "".join(ch for ch in answers.proficiency_value if ch.isdigit())
        if digits and int(digits) < 500:
            return "PICTURE_BOOK"
    if answers.proficiency_system == "CEFR" and answers.proficiency_value.upper() in {
        "PRE-A1",
        "PREA1",
        "A1",
    }:
        return "PICTURE_BOOK"
    return "GRADED_READER"


async def submit_onboarding(
    session: AsyncSession,
    job_id: str,
    answers: OnboardingAnswers,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    """Persist answers, stub-route BookConfig, advance toward outline generation."""
    job = await get_job(session, job_id)
    if JobState(job.state) != JobState.ONBOARDING_QA:
        raise InvalidTransitionError(
            f"Onboarding only accepted in {JobState.ONBOARDING_QA.value}, got {job.state}"
        )

    job.onboarding_json = _dumps(answers)
    await _log_event(session, job, "onboarding_submitted", "Onboarding answers received")

    hooks = hooks or AgentHooks()
    # Agent 1 (Router & Profiler) — heuristic + optional LLM enrichment
    config = await hooks.agent1_route_to_config(job.id, answers)
    if config is None:
        config = BookConfig(
            job_id=job.id,
            target_audience=answers.target_audience,
            render_mode=heuristic_render_mode(answers),  # type: ignore[arg-type]
            proficiency_system=answers.proficiency_system,
            proficiency_value=answers.proficiency_value,
            learning_goal=answers.learning_goal,
            character_profile=answers.character_profile,
            art_style=answers.art_style,
            target_pages=answers.target_pages,
        )

    job.config_json = _dumps(config)
    job.state = JobState.OUTLINE_GENERATION.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "outline_generation_started",
        f"Routed to {config.render_mode}",
        state=JobState.OUTLINE_GENERATION,
    )

    # Agent 2 (Narrative Architect)
    outline = await hooks.agent2_generate_outline(config)
    if outline is None:
        outline = BookOutline(
            book_title="Untitled OmniBook",
            subtitle="Draft outline (stub)",
            cover_prompt="TODO: cover prompt",
            character_sheet_prompt="TODO: character sheet prompt",
            chapters=[],
        )

    job.outline_json = _dumps(outline)
    job.state = JobState.AWAITING_OUTLINE_CONFIRM.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "awaiting_outline_confirm",
        "Outline ready for user confirmation",
        state=JobState.AWAITING_OUTLINE_CONFIRM,
    )
    await session.commit()
    return await get_job(session, job.id)


async def get_outline(session: AsyncSession, job_id: str) -> BookOutline:
    """HITL: fetch current outline (STATE_3 or later once generated)."""
    job = await get_job(session, job_id)
    outline_raw = _loads(job.outline_json)
    if not outline_raw:
        raise InvalidTransitionError("Outline not available yet")
    return BookOutline.model_validate(outline_raw)


async def update_outline(
    session: AsyncSession,
    job_id: str,
    outline: BookOutline,
) -> BookJob:
    """HITL: persist user edits while AWAITING_OUTLINE_CONFIRM (no regen)."""
    job = await get_job(session, job_id)
    if JobState(job.state) != JobState.AWAITING_OUTLINE_CONFIRM:
        raise InvalidTransitionError(
            f"Outline update only in {JobState.AWAITING_OUTLINE_CONFIRM.value}"
        )
    job.outline_json = _dumps(outline)
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "outline_updated",
        "User updated outline (HITL edit)",
        state=JobState.AWAITING_OUTLINE_CONFIRM,
    )
    await session.commit()
    return await get_job(session, job.id)


async def confirm_outline(
    session: AsyncSession,
    job_id: str,
    body: OutlineConfirmRequest,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    job = await get_job(session, job_id)
    if JobState(job.state) != JobState.AWAITING_OUTLINE_CONFIRM:
        raise InvalidTransitionError(
            f"Outline confirm only in {JobState.AWAITING_OUTLINE_CONFIRM.value}"
        )

    if body.outline is not None:
        job.outline_json = _dumps(body.outline)
        await _log_event(session, job, "outline_edited", "User submitted edited outline")

    hooks = hooks or AgentHooks()

    if not body.confirmed:
        # SPEC: user rejects → OUTLINE_GENERATION then Agent 2 re-plans → pause again
        await transition(
            session,
            job,
            JobState.OUTLINE_GENERATION,
            event_type="outline_regenerate_requested",
            message="User requested outline regeneration",
        )
        config_raw = _loads(job.config_json)
        if not config_raw:
            raise InvalidTransitionError("Missing BookConfig for outline regeneration")
        config = BookConfig.model_validate(config_raw)
        outline = await hooks.agent2_generate_outline(config)
        if outline is None:
            raise InvalidTransitionError("Agent 2 failed to regenerate outline")
        job.outline_json = _dumps(outline)
        job.state = JobState.AWAITING_OUTLINE_CONFIRM.value
        job.updated_at = utcnow()
        await _log_event(
            session,
            job,
            "awaiting_outline_confirm",
            "Regenerated outline ready for user confirmation",
            state=JobState.AWAITING_OUTLINE_CONFIRM,
        )
        await session.commit()
        return await get_job(session, job.id)

    await _log_event(session, job, "outline_confirmed", "User confirmed outline")
    job.state = JobState.TEXT_GENERATION_LOOP.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "text_generation_started",
        "Entering text-first generation loop (Agents 3–5)",
        state=JobState.TEXT_GENERATION_LOOP,
    )

    chapters = await hooks.agent3_to_5_text_loop(job)
    if chapters is None:
        chapters = []
    job.chapters_json = _dumps(chapters)
    await sync_chapter_records(session, job, chapters)

    # Text-first gate: stay in TEXT_GENERATION_LOOP until every chapter is APPROVED.
    if not chapters_all_approved(chapters):
        await _log_event(
            session,
            job,
            "text_generation_pending",
            "Chapters not all APPROVED; illustration blocked (text-first)",
            state=JobState.TEXT_GENERATION_LOOP,
        )
        await session.commit()
        return await get_job(session, job.id)

    await _log_event(
        session,
        job,
        "text_approved",
        f"All {len(chapters)} chapter(s) APPROVED (text-first checkpoint)",
        state=JobState.TEXT_GENERATION_LOOP,
    )

    job.state = JobState.CHARACTER_ANCHOR_GEN.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "character_anchor_gen_started",
        "All chapters APPROVED; starting character anchor generation",
        state=JobState.CHARACTER_ANCHOR_GEN,
    )

    # Agent 6 — MOCK character reference sheet (no cloud image weights)
    anchor_path = await hooks.agent6_generate_character_anchor(job)
    job.character_anchor_path = anchor_path
    job.state = JobState.AWAITING_ANCHOR_CONFIRM.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "awaiting_anchor_confirm",
        "Character anchor ready for user lock-in",
        state=JobState.AWAITING_ANCHOR_CONFIRM,
    )
    await session.commit()
    return await get_job(session, job.id)


async def regenerate_anchor(
    session: AsyncSession,
    job_id: str,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    """HITL: regenerate character sheet (STATE_6 → STATE_5 → STATE_6)."""
    job = await get_job(session, job_id)
    if JobState(job.state) != JobState.AWAITING_ANCHOR_CONFIRM:
        raise InvalidTransitionError(
            f"Anchor regenerate only in {JobState.AWAITING_ANCHOR_CONFIRM.value}"
        )
    hooks = hooks or AgentHooks()
    await transition(
        session,
        job,
        JobState.CHARACTER_ANCHOR_GEN,
        event_type="anchor_regenerate_requested",
        message="User requested character anchor regeneration",
    )
    assert_text_first_gate(JobState.CHARACTER_ANCHOR_GEN, list_chapters(job))
    anchor_path = await hooks.agent6_generate_character_anchor(job)
    job.character_anchor_path = anchor_path
    job.state = JobState.AWAITING_ANCHOR_CONFIRM.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "awaiting_anchor_confirm",
        "Regenerated character anchor ready for confirmation",
        state=JobState.AWAITING_ANCHOR_CONFIRM,
    )
    await session.commit()
    return await get_job(session, job.id)


async def confirm_anchor(
    session: AsyncSession,
    job_id: str,
    body: AnchorConfirmRequest,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    job = await get_job(session, job_id)
    if JobState(job.state) != JobState.AWAITING_ANCHOR_CONFIRM:
        raise InvalidTransitionError(
            f"Anchor confirm only in {JobState.AWAITING_ANCHOR_CONFIRM.value}"
        )

    hooks = hooks or AgentHooks()

    if body.regenerate or not body.confirmed:
        return await regenerate_anchor(session, job_id, hooks=hooks)

    await _log_event(session, job, "anchor_confirmed", "User locked character anchor")
    assert_text_first_gate(JobState.ILLUSTRATION_BATCH_GEN, list_chapters(job))
    job.state = JobState.ILLUSTRATION_BATCH_GEN.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "illustration_batch_started",
        "Starting illustration batch (Agent 6 + Vision QA)",
        state=JobState.ILLUSTRATION_BATCH_GEN,
    )

    illustrations = await hooks.agent6_batch_illustrations(job)
    if illustrations is None:
        illustrations = []
    job.illustrations_json = _dumps(illustrations)

    job.state = JobState.INTERACTIVE_PREVIEW_EDIT.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "preview_ready",
        "Illustrations done; interactive preview",
        state=JobState.INTERACTIVE_PREVIEW_EDIT,
    )
    await session.commit()
    return await get_job(session, job.id)


def parse_block_id(block_id: str) -> tuple[int, int]:
    """Parse ``c{chapter}_b{para}`` block ids used by Art Director / Mode C."""
    import re

    m = re.fullmatch(r"c(\d+)_b(\d+)", (block_id or "").strip())
    if not m:
        raise InvalidTransitionError(
            f"Invalid block_id {block_id!r}; expected c{{chapter}}_b{{para}}"
        )
    return int(m.group(1)), int(m.group(2))


def _apply_paragraph_rewrite(
    chapter: ChapterContent,
    para_index: int,
    body: BlockRewriteRequest,
    *,
    render_mode: str,
) -> ChapterContent:
    """1-based paragraph index update; returns a new ChapterContent."""
    if para_index < 1 or para_index > len(chapter.paragraphs):
        raise InvalidTransitionError(
            f"Paragraph index {para_index} out of range "
            f"(chapter {chapter.chapter_index} has {len(chapter.paragraphs)})"
        )
    paras = list(chapter.paragraphs)
    if body.text is not None and body.text.strip():
        new_text = body.text.strip()
    else:
        instruction = (body.instruction or "").strip().lower()
        original = paras[para_index - 1]
        if any(
            key in instruction
            for key in ("降低", "simplify", "easier", "lower", "简单", "难度")
        ):
            new_text = mock_simplify_text(original, [])
            if new_text.strip() == original.strip() and render_mode == "PICTURE_BOOK":
                new_text = safe_picture_book_paragraph(original[:40])
            elif new_text.strip() == original.strip():
                new_text = (
                    "The idea is clear and easy to follow. "
                    + original[:120]
                )
        elif instruction:
            # Deterministic offline paraphrase: prefix instruction tag + scrub
            new_text = mock_simplify_text(original, [])
            if not new_text.strip():
                new_text = original
            new_text = f"{new_text}"
        else:
            raise InvalidTransitionError(
                "Rewrite requires non-empty `text` or `instruction`"
            )
        if render_mode == "PICTURE_BOOK":
            words = new_text.split()
            if len(words) > 60:
                new_text = " ".join(words[:60])
    paras[para_index - 1] = new_text
    return chapter.model_copy(update={"paragraphs": paras})


async def rewrite_block(
    session: AsyncSession,
    job_id: str,
    block_id: str,
    body: BlockRewriteRequest,
) -> BookJob:
    """Partial paragraph rewrite — only the targeted text block changes."""
    job = await get_job(session, job_id)
    current = JobState(job.state)
    if current not in {
        JobState.INTERACTIVE_PREVIEW_EDIT,
        JobState.PDF_COMPILATION,
        JobState.TEXT_GENERATION_LOOP,
    }:
        raise InvalidTransitionError(
            "Block rewrite only in preview / PDF / text states "
            f"(got {current.value})"
        )

    chapter_index, para_index = parse_block_id(block_id)
    chapters = list_chapters(job)
    target = next((c for c in chapters if c.chapter_index == chapter_index), None)
    if target is None:
        raise InvalidTransitionError(f"Chapter {chapter_index} not found")

    config_raw = _loads(job.config_json) or {}
    render_mode = str(config_raw.get("render_mode") or "GRADED_READER")
    updated = _apply_paragraph_rewrite(
        target, para_index, body, render_mode=render_mode
    )
    new_chapters = [
        updated if c.chapter_index == chapter_index else c for c in chapters
    ]
    job.chapters_json = _dumps(new_chapters)
    await sync_chapter_records(session, job, new_chapters)
    # Stay in preview for further Mode C edits
    if current == JobState.PDF_COMPILATION:
        job.state = JobState.INTERACTIVE_PREVIEW_EDIT.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "block_rewrite",
        f"Rewrote block {block_id}",
        state=JobState(job.state),
    )
    await session.commit()
    return await get_job(session, job.id)


async def export_pdf(
    session: AsyncSession,
    job_id: str,
    *,
    prefer_frontend: Optional[bool] = None,
) -> tuple[BookJob, str, int]:
    """STATE_9: Playwright compile → ``public/books/{job_id}/output.pdf``."""
    job = await get_job(session, job_id)
    current = JobState(job.state)
    if current not in {
        JobState.INTERACTIVE_PREVIEW_EDIT,
        JobState.PDF_COMPILATION,
    }:
        raise InvalidTransitionError(
            "PDF export requires INTERACTIVE_PREVIEW_EDIT "
            f"(got {current.value})"
        )

    chapters = list_chapters(job)
    if not chapters_all_approved(chapters):
        raise TextFirstViolationError(
            "All chapters must be APPROVED before PDF export"
        )

    if current == JobState.INTERACTIVE_PREVIEW_EDIT:
        job.state = JobState.PDF_COMPILATION.value
        job.updated_at = utcnow()
        await _log_event(
            session,
            job,
            "pdf_compilation_started",
            "STATE_9 Playwright PDF compilation",
            state=JobState.PDF_COMPILATION,
        )

    payload = job_to_payload(job)
    # Ensure state on payload reflects PDF_COMPILATION
    payload = payload.model_copy(update={"state": JobState.PDF_COMPILATION})

    settings = get_settings()
    books_root = Path(settings.public_books_dir)
    pdf_path, expected_pages = await export_book_pdf(
        payload,
        prefer_frontend=prefer_frontend,
        books_root=books_root,
    )

    job.state = JobState.PDF_COMPILATION.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "pdf_export_completed",
        f"Wrote {pdf_path} (expected_min_pages≥{expected_pages})",
        state=JobState.PDF_COMPILATION,
    )
    await session.commit()
    refreshed = await get_job(session, job.id)
    return refreshed, str(pdf_path), expected_min_page_count(payload)


async def redraw_illustration(
    session: AsyncSession,
    job_id: str,
    body: IllustrationRedrawRequest,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    """Partial redraw of one page image — siblings + anchor hashes unchanged."""
    job = await get_job(session, job_id)
    current = JobState(job.state)
    if current not in {
        JobState.INTERACTIVE_PREVIEW_EDIT,
        JobState.ILLUSTRATION_BATCH_GEN,
        JobState.PDF_COMPILATION,
    }:
        raise InvalidTransitionError(
            "Illustration redraw only after batch gen / preview "
            f"(got {current.value})"
        )

    chapters = list_chapters(job)
    assert_text_first_gate(JobState.ILLUSTRATION_BATCH_GEN, chapters)
    if not job.character_anchor_path:
        raise InvalidTransitionError("Character anchor must be locked before redraw")

    illustrations_raw = _loads(job.illustrations_json) or []
    assets = [IllustrationAsset.model_validate(i) for i in illustrations_raw]
    if not assets:
        raise InvalidTransitionError("No illustrations available to redraw")

    target: IllustrationAsset | None = None
    if body.asset_id:
        target = next((a for a in assets if a.asset_id == body.asset_id), None)
    elif body.page_number is not None:
        target = next(
            (a for a in assets if a.page_number == body.page_number), None
        )
    else:
        raise InvalidTransitionError(
            "Redraw requires asset_id or page_number"
        )
    if target is None:
        raise InvalidTransitionError(
            f"Illustration not found for asset_id={body.asset_id!r} "
            f"page_number={body.page_number!r}"
        )

    hooks = hooks or AgentHooks()
    await _log_event(
        session,
        job,
        "illustration_redraw_started",
        f"Partial redraw of {target.asset_id} (page {target.page_number})",
        state=current,
    )
    updated = await hooks.agent6_redraw_illustration(
        job, target, prompt_override=body.prompt_override
    )
    if updated is None:
        raise InvalidTransitionError("Agent 6 refused redraw (text-first / anchor)")

    new_assets = [
        updated if a.asset_id == updated.asset_id else a for a in assets
    ]
    job.illustrations_json = _dumps(new_assets)
    job.state = JobState.INTERACTIVE_PREVIEW_EDIT.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "illustration_redraw_completed",
        f"Redrawn {updated.asset_id}; siblings unchanged",
        state=JobState.INTERACTIVE_PREVIEW_EDIT,
    )
    await session.commit()
    return await get_job(session, job.id)


def pdf_public_url(job_id: str) -> str:
    """URL path served by StaticFiles mount at ``/books``."""
    return f"/books/{job_id}/output.pdf"


def job_to_status_dict(job: BookJob) -> dict[str, Any]:
    config_raw = _loads(job.config_json)
    outline_raw = _loads(job.outline_json)
    return {
        "job_id": job.id,
        "state": JobState(job.state),
        "config": BookConfig.model_validate(config_raw) if config_raw else None,
        "outline": BookOutline.model_validate(outline_raw) if outline_raw else None,
        "chapters": list_chapters(job),
        "character_anchor_path": job.character_anchor_path,
        "events": list_events(job),
    }


def job_to_payload(job: BookJob) -> BookPayload:
    config_raw = _loads(job.config_json)
    outline_raw = _loads(job.outline_json)
    chapters_raw = _loads(job.chapters_json) or []
    illustrations_raw = _loads(job.illustrations_json) or []
    return BookPayload(
        job_id=job.id,
        state=JobState(job.state),
        config=BookConfig.model_validate(config_raw) if config_raw else None,
        outline=BookOutline.model_validate(outline_raw) if outline_raw else None,
        chapters=[ChapterContent.model_validate(c) for c in chapters_raw],
        illustrations=[IllustrationAsset.model_validate(i) for i in illustrations_raw],
        character_anchor_path=job.character_anchor_path,
    )


def list_chapters(job: BookJob) -> list[ChapterContent]:
    chapters_raw = _loads(job.chapters_json) or []
    return [ChapterContent.model_validate(c) for c in chapters_raw]


def list_events(job: BookJob) -> list[JobEventSchema]:
    """Serialize append-only job_events for API / pipeline-order assertions.

    Prefer jobs loaded via ``get_job`` (selectinload events). If the
    relationship was not eagerly loaded, return [] instead of lazy IO.
    """
    from sqlalchemy import inspect as sa_inspect

    events: list[JobEventSchema] = []
    insp = sa_inspect(job)
    if "events" not in insp.unloaded:
        event_rows = job.events or []
    else:
        event_rows = []
    for event in event_rows:
        created = event.created_at
        if hasattr(created, "isoformat"):
            created_str = created.isoformat()
        else:
            created_str = str(created)
        events.append(
            JobEventSchema(
                id=event.id,
                job_id=event.job_id,
                state=JobState(event.state),
                event_type=event.event_type,
                message=event.message or "",
                created_at=created_str,
            )
        )
    return events


async def start_illustration_batch(
    session: AsyncSession,
    job_id: str,
    hooks: Optional[AgentHooks] = None,
) -> BookJob:
    """Explicit illustration kickoff with Text-First guard (SPEC invariant #1).

    Refuses unless every chapter is APPROVED and the job is ready for art
    (AWAITING_ANCHOR_CONFIRM with locked path, or ILLUSTRATION_BATCH_GEN).
    Prefer confirm_anchor for the normal human-in-the-loop path.
    """
    job = await get_job(session, job_id)
    chapters = list_chapters(job)
    # Text-First: illustration APIs must refuse if any chapter is not APPROVED.
    assert_text_first_gate(JobState.ILLUSTRATION_BATCH_GEN, chapters)

    current = JobState(job.state)
    if current == JobState.AWAITING_ANCHOR_CONFIRM:
        return await confirm_anchor(
            session,
            job_id,
            AnchorConfirmRequest(confirmed=True, regenerate=False),
            hooks=hooks,
        )
    if current != JobState.ILLUSTRATION_BATCH_GEN:
        raise InvalidTransitionError(
            f"Illustration batch only from "
            f"{JobState.AWAITING_ANCHOR_CONFIRM.value} / "
            f"{JobState.ILLUSTRATION_BATCH_GEN.value}, got {current.value}"
        )

    hooks = hooks or AgentHooks()
    illustrations = await hooks.agent6_batch_illustrations(job)
    if illustrations is None:
        illustrations = []
    job.illustrations_json = _dumps(illustrations)
    job.state = JobState.INTERACTIVE_PREVIEW_EDIT.value
    job.updated_at = utcnow()
    await _log_event(
        session,
        job,
        "preview_ready",
        "Illustration batch complete; interactive preview",
        state=JobState.INTERACTIVE_PREVIEW_EDIT,
    )
    await session.commit()
    return await get_job(session, job.id)
