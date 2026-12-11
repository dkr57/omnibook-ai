"""Playwright Chromium PDF compilation (SPEC STATE_9).

Prefers a live frontend print URL when reachable; otherwise uses the
backend self-contained HTML renderer (``print_html``) via ``file://``.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.config import get_settings
from app.schemas import BookPayload
from app.services.print_html import expected_min_page_count, write_print_html

logger = logging.getLogger(__name__)

DEFAULT_FRONTEND_PRINT = "http://127.0.0.1:3000/print/{job_id}"


async def _frontend_print_reachable(
    url: str, *, job_id: str, timeout: float = 1.5
) -> bool:
    """Require a live HTML print page that actually references this job.

    Avoids picking up an unfinished Next.js stub that returns 200 but has no
    book content (would under-count PDF pages in QA).
    """
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return False
            ctype = resp.headers.get("content-type") or ""
            if "text/html" not in ctype:
                return False
            body = resp.text or ""
            return job_id in body and ("chapter" in body.lower() or "Chapter" in body)
    except Exception:
        return False


def book_output_dir(job_id: str, books_root: Optional[Path] = None) -> Path:
    settings = get_settings()
    root = books_root or Path(settings.public_books_dir)
    path = root / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def _should_prefer_frontend(explicit: Optional[bool] = None) -> bool:
    if explicit is not None:
        return explicit
    flag = os.environ.get("OMNIBOOK_FORCE_BACKEND_PRINT", "").strip().lower()
    if flag in {"1", "true", "yes", "on"}:
        return False
    use_fe = os.environ.get("OMNIBOOK_USE_FRONTEND_PRINT", "").strip().lower()
    if use_fe in {"0", "false", "no", "off"}:
        return False
    return True


async def resolve_print_source(
    payload: BookPayload,
    *,
    prefer_frontend: Optional[bool] = None,
    frontend_print_template: str = DEFAULT_FRONTEND_PRINT,
    books_root: Optional[Path] = None,
) -> tuple[str, Path]:
    """Return (playwright_url, html_path_written_or_placeholder).

    Always writes a backend HTML snapshot under the job folder for audits /
    offline re-export. When a *content-bearing* frontend print route is up,
    Playwright loads that URL instead.
    """
    out_dir = book_output_dir(payload.job_id, books_root)
    html_path = write_print_html(payload, out_dir / "print.html")

    if _should_prefer_frontend(prefer_frontend):
        env_override = os.environ.get("OMNIBOOK_PRINT_URL", "").strip()
        candidate = env_override or frontend_print_template.format(
            job_id=payload.job_id
        )
        if await _frontend_print_reachable(candidate, job_id=payload.job_id):
            logger.info("PDF export using frontend print URL %s", candidate)
            return candidate, html_path

    file_url = html_path.resolve().as_uri()
    logger.info("PDF export using backend HTML %s", file_url)
    return file_url, html_path


async def compile_pdf_with_playwright(
    print_url: str,
    output_pdf: Path,
    *,
    wait_ms: int = 300,
) -> Path:
    """Headless Chromium → print-ready PDF at ``output_pdf``."""
    from playwright.async_api import async_playwright

    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    # Free-tier Render (~512MB): avoid /dev/shm + GPU; single-process; always close.
    launch_args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--single-process",
    ]
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=launch_args)
        try:
            page = await browser.new_page()
            # file:// and http(s) both supported
            await page.goto(print_url, wait_until="load", timeout=60_000)
            await page.emulate_media(media="print")
            if wait_ms > 0:
                await page.wait_for_timeout(wait_ms)
            await page.pdf(
                path=str(output_pdf),
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                margin={
                    "top": "0mm",
                    "right": "0mm",
                    "bottom": "0mm",
                    "left": "0mm",
                },
            )
        finally:
            await browser.close()

    if not output_pdf.is_file() or output_pdf.stat().st_size == 0:
        raise RuntimeError(f"Playwright produced empty PDF at {output_pdf}")
    return output_pdf


async def export_book_pdf(
    payload: BookPayload,
    *,
    prefer_frontend: Optional[bool] = None,
    books_root: Optional[Path] = None,
) -> tuple[Path, int]:
    """Compile PDF for a book payload. Returns (pdf_path, expected_min_pages)."""
    settings = get_settings()
    root = books_root or Path(settings.public_books_dir)
    out_dir = book_output_dir(payload.job_id, root)
    pdf_path = out_dir / "output.pdf"

    print_url, _html = await resolve_print_source(
        payload,
        prefer_frontend=prefer_frontend,
        books_root=root,
    )
    # file:// URLs must stay absolute; strip accidental wrapping
    if urlparse(print_url).scheme not in {"http", "https", "file"}:
        print_url = Path(print_url).resolve().as_uri()

    await compile_pdf_with_playwright(print_url, pdf_path)
    return pdf_path, expected_min_page_count(payload)
