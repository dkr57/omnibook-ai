"""Vision QA fail → one automatic redraw (Agent 6 / SPEC §4 STATE_7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.agents.art_director import ArtDirectorAgent
from app.gateway.image import MockImageProvider
from app.gateway.llm import MockLLMProvider
from app.gateway.vision import MockVisionQAProvider
from app.schemas import BookConfig, ChapterContent


@pytest.mark.asyncio
async def test_vision_qa_fail_triggers_one_redraw(tmp_path):
    """Forced Vision fail on first critique → second generate call (redraw)."""
    image = MockImageProvider()
    vision = MockVisionQAProvider(fail_first_n=1)
    agent = ArtDirectorAgent(llm=MockLLMProvider(), image=image, vision=vision)

    config = BookConfig(
        job_id="vision-qa-job",
        target_audience="preschool",
        render_mode="PICTURE_BOOK",
        proficiency_system="LEXILE",
        proficiency_value="250L",
        learning_goal="courage",
        character_profile="Space Bear — soft astronaut",
        art_style="watercolor",
        target_pages=4,
    )
    chapters = [
        ChapterContent(
            chapter_index=1,
            title="Page 1",
            paragraphs=["I see the soft night sky."],
            calculated_lexile=200,
            cefr_match_rate=1.0,
            annotations=[],
            grammar_notes=[],
            quizzes=[],
            parent_prompt="Why is the bear brave?",
            status="APPROVED",
        )
    ]

    # Refuse without text approval / lock
    with pytest.raises(RuntimeError, match="APPROVED"):
        await agent.generate_illustrations(
            config,
            chapters,
            job_id="vision-qa-job",
            reference_image_path=str(tmp_path / "missing.png"),
            output_dir=str(tmp_path),
            text_approved=False,
            anchor_locked=True,
        )

    anchor = await agent.generate_character_anchor(
        config,
        job_id="vision-qa-job",
        output_dir=str(tmp_path),
        text_approved=True,
    )
    assert Path(anchor).is_file()

    assets = await agent.generate_illustrations(
        config,
        chapters,
        job_id="vision-qa-job",
        reference_image_path=anchor,
        output_dir=str(tmp_path),
        text_approved=True,
        anchor_locked=True,
    )
    assert len(assets) == 1
    assert assets[0].vision_qa_passed is True
    assert "redraw" in assets[0].vision_qa_feedback.lower() or "First pass" in assets[
        0
    ].vision_qa_feedback
    # 1 anchor + 2 page generates (initial + redraw)
    assert len(image.calls) >= 3
    assert len(vision.calls) >= 2
