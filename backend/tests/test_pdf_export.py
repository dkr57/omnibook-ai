"""SPEC §6.6 — PDF print integrity (Playwright + PyMuPDF).

Calls ``POST /api/books/{job_id}/export-pdf`` under USE_MOCK_AI, then asserts:
  - page count ≥ expected (cover / half-title / TOC / chapters / back)
  - no zero-byte / empty pages
  - embedded images decode without error
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.schemas import JobState


@pytest.mark.asyncio
async def test_pdf_export_integrity(api_client):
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

    # Mode C: paragraph rewrite still works before export
    rewritten = await client.post(
        f"/api/books/{job_id}/blocks/c1_b1/rewrite",
        json={"instruction": "降低本段难度"},
    )
    assert rewritten.status_code == 200, rewritten.text
    ch1 = next(c for c in rewritten.json()["chapters"] if c["chapter_index"] == 1)
    assert ch1["paragraphs"][0].strip()

    exported = await client.post(f"/api/books/{job_id}/export-pdf")
    assert exported.status_code == 200, exported.text
    body = exported.json()
    assert body["state"] == JobState.PDF_COMPILATION.value
    assert body["pdf_url"] == f"/books/{job_id}/output.pdf"
    pdf_path = Path(body["pdf_path"])
    assert pdf_path.is_file(), pdf_path
    assert pdf_path.stat().st_size > 0
    expected_min = int(body["expected_min_pages"])
    assert expected_min >= 5

    # Static mount serves the PDF bytes
    static = await client.get(body["pdf_url"])
    assert static.status_code == 200, static.text
    assert static.headers.get("content-type", "").startswith("application/pdf")
    assert len(static.content) > 0

    import pymupdf

    doc = pymupdf.open(pdf_path)
    try:
        page_count = doc.page_count
        assert page_count >= expected_min, (
            f"PDF pages {page_count} < expected_min {expected_min}"
        )

        for i in range(page_count):
            page = doc.load_page(i)
            # Non-empty render (no blank/zero-byte page)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(0.5, 0.5))
            assert pix.width > 0 and pix.height > 0
            assert len(pix.samples) > 0
            # Text or image content should exist on most pages
            text = (page.get_text("text") or "").strip()
            images = page.get_images(full=True)
            assert text or images, f"Page {i + 1} has neither text nor images"

        # At least one embedded image across the document (cover / chapter art)
        total_images = sum(len(doc.load_page(i).get_images(full=True)) for i in range(page_count))
        assert total_images >= 1, "Expected embedded illustrations in PDF"

        # Validate image xref streams are readable (not corrupt)
        checked = 0
        for i in range(page_count):
            for img in doc.load_page(i).get_images(full=True):
                xref = img[0]
                try:
                    extracted = doc.extract_image(xref)
                except Exception as exc:  # noqa: BLE001 — assert quality gate
                    pytest.fail(f"Corrupt image xref={xref} on page {i + 1}: {exc}")
                assert extracted and extracted.get("image"), xref
                assert len(extracted["image"]) > 0
                checked += 1
                if checked >= 3:
                    break
            if checked >= 3:
                break
        assert checked >= 1
    finally:
        doc.close()


@pytest.mark.asyncio
async def test_backend_print_html_route(api_client):
    """Backend `/print/{job_id}` is self-contained (no Next.js)."""
    client = api_client
    created = await client.post(
        "/api/books",
        json={
            "target_audience": "high_school",
            "proficiency_system": "CEFR",
            "proficiency_value": "B2",
            "learning_goal": "IELTS reading",
            "character_profile": "Maya - science journalist",
            "art_style": "editorial line art",
            "target_pages": 8,
        },
    )
    job_id = created.json()["job_id"]
    await client.post(f"/api/books/{job_id}/outline/confirm", json={"confirmed": True})
    await client.post(f"/api/books/{job_id}/anchor/confirm", json={"confirmed": True})

    html = await client.get(f"/print/{job_id}")
    assert html.status_code == 200
    assert "text/html" in html.headers.get("content-type", "")
    assert "OmniBook" in html.text
    assert f'data-job-id="{job_id}"' in html.text
