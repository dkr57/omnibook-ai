"""Agent 3: Chapter Writer — rolling-context prose via Prompt 2."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from app.agents.base import GatewayBackedAgent
from app.agents.narrative_architect import _split_character
from app.prompts import build_chapter_writer_prompt
from app.schemas import BookConfig, BookOutline, ChapterContent, ChapterOutline


class ChapterWriterAgent(GatewayBackedAgent):
    """Write one chapter with continuity context; returns draft ChapterContent."""

    async def write_chapter(
        self,
        config: BookConfig,
        outline: BookOutline,
        chapter_index: int,
        *,
        rolling_summary: str = "",
        last_paragraph: str = "",
        world_building_bible: str = "",
        target_word_count: Optional[int] = None,
        plot_beats: Optional[Sequence[str]] = None,
        assigned_vocab: Optional[Sequence[str]] = None,
        qa_feedback: str = "",
    ) -> ChapterContent:
        chapter_meta = self._find_chapter(outline, chapter_index)
        name, desc = _split_character(config.character_profile)
        beats = list(plot_beats) if plot_beats is not None else (
            [chapter_meta.summary] if chapter_meta.summary else []
        )
        vocab = list(assigned_vocab) if assigned_vocab is not None else list(
            chapter_meta.key_vocabulary
        )
        words = target_word_count or (
            50 if config.render_mode == "PICTURE_BOOK" else 800
        )

        prompt = build_chapter_writer_prompt(
            book_title=outline.book_title,
            world_building_bible=world_building_bible
            or outline.subtitle
            or "Consistent story world.",
            character_name=name,
            character_description=desc,
            proficiency_scale=config.proficiency_system,
            proficiency_value=config.proficiency_value,
            previous_chapter_summary=rolling_summary,
            last_paragraph_of_previous_chapter=last_paragraph,
            chapter_index=chapter_index,
            chapter_title=chapter_meta.title,
            target_word_count=words,
            plot_beats=beats,
            assigned_vocab=vocab,
        )
        if qa_feedback:
            prompt = (
                f"{prompt}\n\n# QA Rewrite Feedback (apply locally; keep plot)\n"
                f"{qa_feedback}\n"
            )
        raw = await self.llm.generate_json(
            prompt,
            schema_name="chapter",
            chapter_index=chapter_index,
            chapter_title=chapter_meta.title,
            render_mode=config.render_mode,
            target_word_count=words,
            qa_feedback=qa_feedback or None,
        )
        return self._to_chapter_content(raw, chapter_meta)

    def _find_chapter(self, outline: BookOutline, chapter_index: int) -> ChapterOutline:
        for ch in outline.chapters:
            if ch.chapter_index == chapter_index:
                return ch
        if outline.chapters:
            # fallback by position
            pos = max(0, min(chapter_index - 1, len(outline.chapters) - 1))
            return outline.chapters[pos]
        return ChapterOutline(
            chapter_index=chapter_index,
            title=f"Chapter {chapter_index}",
            page_range=f"Page {chapter_index}",
            summary="",
            key_vocabulary=[],
            visual_scene_brief="",
        )

    def _to_chapter_content(
        self, raw: dict[str, Any], meta: ChapterOutline
    ) -> ChapterContent:
        blocks = raw.get("blocks") or []
        paragraphs: list[str] = []
        for block in blocks:
            if isinstance(block, dict) and block.get("text"):
                paragraphs.append(str(block["text"]))
            elif isinstance(block, str):
                paragraphs.append(block)
        if not paragraphs:
            paragraphs = [str(raw.get("last_paragraph") or meta.summary or "...")]

        return ChapterContent(
            chapter_index=int(raw.get("chapter_index") or meta.chapter_index),
            title=str(raw.get("chapter_title") or meta.title),
            paragraphs=paragraphs,
            calculated_lexile=0,
            cefr_match_rate=0.0,
            annotations=[],
            grammar_notes=[],
            quizzes=[],
            parent_prompt=None,
            status="DRAFT",
        )

    @staticmethod
    def extract_continuity(raw_or_chapter: Any) -> tuple[str, str]:
        """Return (summary_for_next, last_paragraph) from LLM raw or ChapterContent."""
        if isinstance(raw_or_chapter, ChapterContent):
            last = raw_or_chapter.paragraphs[-1] if raw_or_chapter.paragraphs else ""
            summary = " ".join(raw_or_chapter.paragraphs)[:500]
            return summary, last
        if isinstance(raw_or_chapter, dict):
            return (
                str(raw_or_chapter.get("summary_for_next_chapter") or ""),
                str(raw_or_chapter.get("last_paragraph") or ""),
            )
        return "", ""
