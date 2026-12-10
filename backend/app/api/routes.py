"""HTTP API routes for OmniBook AI (M2–M4: text, vision, PDF).

Surface:
  GET  /health
  POST /api/books                 (empty job OR onboarding body)
  GET  /api/books/{job_id}
  POST /api/books/{job_id}/onboarding
  GET  /api/books/{job_id}/outline
  PUT  /api/books/{job_id}/outline
  POST /api/books/{job_id}/outline/confirm   (+ confirm-outline alias)
  POST /api/books/{job_id}/anchor/confirm    (lock character sheet)
  POST /api/books/{job_id}/anchor/regenerate (HITL regenerate sheet)
  POST /api/books/{job_id}/illustrations/generate
  POST /api/books/{job_id}/illustrations/redraw
  POST /api/books/{job_id}/blocks/{block_id}/rewrite
  POST /api/books/{job_id}/blocks/{block_id}/regenerate-image
  POST /api/books/{job_id}/export-pdf
  GET  /print/{job_id}            (backend HTML print template)
  GET  /api/books/{job_id}/chapters
  GET  /api/books/{job_id}/payload
  GET  /api/books/{job_id}/events

Text-First invariant (SPEC §1): illustration endpoints refuse unless every
chapter status is APPROVED.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app import state_machine as sm
from app.db import get_session
from app.schemas import (
    AnchorConfirmRequest,
    BlockRegenerateImageRequest,
    BlockRewriteRequest,
    BookOutline,
    BookPayload,
    ChapterContent,
    IllustrationRedrawRequest,
    JobCreateResponse,
    JobEventSchema,
    JobState,
    JobStatusResponse,
    OnboardingAnswers,
    OutlineConfirmRequest,
    PdfExportResponse,
)
from app.services.print_html import render_print_html

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "omnibook-ai"}


@router.post(
    "/api/books",
    status_code=status.HTTP_201_CREATED,
)
async def create_book(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> JobCreateResponse | JobStatusResponse:
    """Create an empty job, or create+onboard when a JSON body is provided.

    Empty / missing body → ``ONBOARDING_Q&A`` (then POST ``.../onboarding``).
    """
    raw = await request.body()
    if not raw.strip():
        job = await sm.create_job(session)
        return JobCreateResponse(job_id=job.id, state=job.state)  # type: ignore[arg-type]
    try:
        body = OnboardingAnswers.model_validate_json(raw)
        job = await sm.create_book_from_onboarding(session, body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.get("/api/books/{job_id}", response_model=JobStatusResponse)
async def get_book_job(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    try:
        job = await sm.get_job(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/onboarding",
    response_model=JobStatusResponse,
)
async def submit_onboarding(
    job_id: str,
    body: OnboardingAnswers,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    try:
        job = await sm.submit_onboarding(session, job_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.get(
    "/api/books/{job_id}/outline",
    response_model=BookOutline,
)
async def get_outline(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> BookOutline:
    """HITL: read current BookOutline while awaiting confirmation."""
    try:
        return await sm.get_outline(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.put(
    "/api/books/{job_id}/outline",
    response_model=JobStatusResponse,
)
async def update_outline(
    job_id: str,
    body: BookOutline,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    """HITL: save edited outline without advancing state."""
    try:
        job = await sm.update_outline(session, job_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/outline/confirm",
    response_model=JobStatusResponse,
)
async def confirm_outline(
    job_id: str,
    body: OutlineConfirmRequest,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    """Human-in-the-loop outline confirm → TEXT_GENERATION_LOOP (Agents 3–5)."""
    try:
        job = await sm.confirm_outline(session, job_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/confirm-outline",
    response_model=JobStatusResponse,
    include_in_schema=False,
)
async def confirm_outline_alias(
    job_id: str,
    body: OutlineConfirmRequest,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    return await confirm_outline(job_id, body, session)


@router.get(
    "/api/books/{job_id}/events",
    response_model=list[JobEventSchema],
)
async def get_book_events(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> list[JobEventSchema]:
    """Append-only event log with timestamps (for test_pipeline_order)."""
    try:
        job = await sm.get_job(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    return sm.list_events(job)


@router.post(
    "/api/books/{job_id}/anchor/regenerate",
    response_model=JobStatusResponse,
)
async def regenerate_anchor(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    """HITL: regenerate character reference sheet (stay at AWAITING_ANCHOR_CONFIRM)."""
    try:
        job = await sm.regenerate_anchor(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.TextFirstViolationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/anchor/confirm",
    response_model=JobStatusResponse,
)
async def confirm_anchor(
    job_id: str,
    body: AnchorConfirmRequest,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    """Lock character anchor → ILLUSTRATION_BATCH_GEN (text-first gated).

    ``regenerate=true`` or ``confirmed=false`` still regenerates (compat path);
    prefer ``POST .../anchor/regenerate`` for explicit HITL regenerate.
    """
    try:
        job = await sm.confirm_anchor(session, job_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.TextFirstViolationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/illustrations/generate",
    response_model=JobStatusResponse,
)
async def generate_illustrations(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    """Kick illustration batch — refuses unless all chapters APPROVED."""
    try:
        job = await sm.start_illustration_batch(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.TextFirstViolationError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Text-first refusal: {exc}",
        ) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return JobStatusResponse(**sm.job_to_status_dict(job))


@router.post(
    "/api/books/{job_id}/illustrations/redraw",
    response_model=BookPayload,
)
async def redraw_illustration(
    job_id: str,
    body: IllustrationRedrawRequest,
    session: AsyncSession = Depends(get_session),
) -> BookPayload:
    """Partial redraw of one page — siblings + character anchor unchanged."""
    try:
        job = await sm.redraw_illustration(session, job_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.TextFirstViolationError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Text-first refusal: {exc}",
        ) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return sm.job_to_payload(job)


@router.get("/api/books/{job_id}/chapters", response_model=list[ChapterContent])
async def list_chapters(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> list[ChapterContent]:
    try:
        job = await sm.get_job(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    return sm.list_chapters(job)


@router.get("/api/books/{job_id}/payload", response_model=BookPayload)
async def get_book_payload(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> BookPayload:
    try:
        job = await sm.get_job(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    return sm.job_to_payload(job)


@router.post(
    "/api/books/{job_id}/blocks/{block_id}/rewrite",
    response_model=BookPayload,
)
async def rewrite_block(
    job_id: str,
    block_id: str,
    body: BlockRewriteRequest,
    session: AsyncSession = Depends(get_session),
) -> BookPayload:
    """Partial paragraph rewrite (Mode C) — only the named block changes."""
    try:
        job = await sm.rewrite_block(session, job_id, block_id, body)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return sm.job_to_payload(job)


@router.post(
    "/api/books/{job_id}/blocks/{block_id}/regenerate-image",
    response_model=BookPayload,
)
async def regenerate_block_image(
    job_id: str,
    block_id: str,
    body: BlockRegenerateImageRequest | None = None,
    session: AsyncSession = Depends(get_session),
) -> BookPayload:
    """Alias for illustration redraw scoped by ``block_id`` (asset_id)."""
    body = body or BlockRegenerateImageRequest()
    redraw = IllustrationRedrawRequest(
        asset_id=block_id,
        prompt_override=body.prompt_override,
    )
    return await redraw_illustration(job_id, redraw, session)


@router.post(
    "/api/books/{job_id}/export-pdf",
    response_model=PdfExportResponse,
)
async def export_pdf(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> PdfExportResponse:
    """STATE_9: Playwright Chromium → ``public/books/{job_id}/output.pdf``."""
    try:
        job, pdf_path, expected_pages = await sm.export_pdf(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except sm.TextFirstViolationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except sm.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from None

    from pathlib import Path

    html_path = Path(pdf_path).with_name("print.html")
    return PdfExportResponse(
        job_id=job.id,
        state=JobState(job.state),
        pdf_path=pdf_path,
        pdf_url=sm.pdf_public_url(job.id),
        expected_min_pages=expected_pages,
        print_html_path=str(html_path) if html_path.is_file() else None,
    )


@router.post(
    "/api/books/{job_id}/pdf",
    response_model=PdfExportResponse,
    include_in_schema=False,
)
async def export_pdf_alias(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> PdfExportResponse:
    return await export_pdf(job_id, session)


@router.get("/print/{job_id}", response_class=HTMLResponse)
async def print_book_html(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    """Backend print template (Playwright / CI when Next.js is not running)."""
    try:
        job = await sm.get_job(session, job_id)
    except sm.JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    html = render_print_html(sm.job_to_payload(job))
    return HTMLResponse(content=html)
