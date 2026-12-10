"""AgentHooks — injectable interfaces for the state machine (SPEC §4).

MOCK-mode agents 1–6 are fully callable offline via ``create_gateway()``.
Linguistic QA uses deterministic ``app.nlp`` (wordbank critic).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, List, Optional

from app.agents.art_director import ArtDirectorAgent
from app.agents.chapter_writer import ChapterWriterAgent
from app.agents.linguistic_qa import LinguisticQACriticAgent
from app.agents.narrative_architect import NarrativeArchitectAgent
from app.agents.pedagogy_designer import PedagogyDesignerAgent
from app.agents.router import RouterAgent
from app.gateway import GatewayBundle, create_gateway
from app.nlp.rewrite import (
    mock_simplify_text,
    rewrite_until_pass,
    safe_graded_reader_paragraphs,
    safe_picture_book_paragraph,
)
from app.schemas import (
    BookConfig,
    BookOutline,
    ChapterContent,
    IllustrationAsset,
    OnboardingAnswers,
    PedagogyData,
    QAReport,
)

if TYPE_CHECKING:
    from app.models import BookJob

MAX_QA_RETRIES = 3


class AgentHooks:
    """Injectable agent interfaces for the state machine.

    Construct with an optional ``GatewayBundle`` (from ``create_gateway()``) so
    tests can inject Mock providers explicitly.
    """

    def __init__(self, gateway: Optional[GatewayBundle] = None) -> None:
        self.gateway = gateway or create_gateway()
        self.router = RouterAgent(gateway=self.gateway)
        self.narrative = NarrativeArchitectAgent(gateway=self.gateway)
        self.chapter_writer = ChapterWriterAgent(gateway=self.gateway)
        self.linguistic_qa = LinguisticQACriticAgent()
        self.pedagogy = PedagogyDesignerAgent(gateway=self.gateway)
        self.art_director = ArtDirectorAgent(gateway=self.gateway)

    async def agent1_route_to_config(
        self, job_id: str, answers: OnboardingAnswers
    ) -> Optional[BookConfig]:
        """Agent 1: Router & Profiler — map onboarding → BookConfig."""
        return await self.router.route(job_id, answers)

    async def agent2_generate_outline(
        self, config: BookConfig
    ) -> Optional[BookOutline]:
        """Agent 2: Narrative Architect — BookConfig → BookOutline."""
        return await self.narrative.generate_outline(config)

    async def agent3_write_chapter(
        self,
        config: BookConfig,
        outline: BookOutline,
        chapter_index: int,
        rolling_summary: str,
        last_paragraph: str = "",
        *,
        qa_feedback: str = "",
    ) -> Optional[ChapterContent]:
        """Agent 3: Chapter Writer — sequential coherent prose."""
        return await self.chapter_writer.write_chapter(
            config,
            outline,
            chapter_index,
            rolling_summary=rolling_summary,
            last_paragraph=last_paragraph,
            qa_feedback=qa_feedback,
        )

    async def agent4_linguistic_qa(
        self,
        chapter: ChapterContent,
        config: BookConfig,
        *,
        annotated_words: Optional[List[str]] = None,
        key_vocabulary: Optional[List[str]] = None,
    ) -> Optional[QAReport]:
        """Agent 4: Linguistic QA Critic — MUST use deterministic NLP (app.nlp)."""
        return await self.linguistic_qa.critique(
            chapter,
            config,
            annotated_words=annotated_words,
            key_vocabulary=key_vocabulary,
        )

    async def agent5_pedagogy(
        self, chapter: ChapterContent, config: BookConfig
    ) -> Optional[PedagogyData]:
        """Agent 5: Pedagogy Designer — annotations / quizzes / parent prompts."""
        return await self.pedagogy.design(chapter, config)

    async def agent3_to_5_text_loop(
        self, job: "BookJob"
    ) -> Optional[List[ChapterContent]]:
        """Orchestrate Agents 3→4→5 serially per chapter until all APPROVED.

        Text-first invariant: never starts illustrations.
        QA rewrite loop retries ≤ ``MAX_QA_RETRIES`` per chapter.
        """
        if not job.config_json or not job.outline_json:
            return []

        config = BookConfig.model_validate(json.loads(job.config_json))
        outline = BookOutline.model_validate(json.loads(job.outline_json))
        chapters: list[ChapterContent] = []
        rolling = ""
        last_para = ""

        for meta in outline.chapters:
            draft: ChapterContent | None = None
            report: QAReport | None = None
            feedback = ""
            vocab = list(meta.key_vocabulary or [])

            for attempt in range(MAX_QA_RETRIES + 1):
                draft = await self.agent3_write_chapter(
                    config,
                    outline,
                    meta.chapter_index,
                    rolling,
                    last_paragraph=last_para,
                    qa_feedback=feedback,
                )
                if draft is None:
                    break

                report = await self.agent4_linguistic_qa(
                    draft, config, key_vocabulary=vocab
                )
                if report is None:
                    draft.status = "QA_FAILED"
                    break
                report.retry_count = attempt
                if report.passed:
                    draft.status = "APPROVED"
                    draft.calculated_lexile = report.lexile
                    break

                draft.status = "QA_FAILED"
                draft.calculated_lexile = report.lexile
                feedback = (
                    report.feedback
                    or report.rewrite_instructions
                    or (
                        "Simplify out-of-level words: "
                        + ", ".join(report.out_of_level_words)
                    )
                )

                if attempt < MAX_QA_RETRIES:
                    draft = self._deterministic_rewrite(
                        draft,
                        report,
                        config,
                        beat_hint=meta.summary or meta.title,
                    )
                    report2 = await self.agent4_linguistic_qa(
                        draft, config, key_vocabulary=vocab
                    )
                    if report2 and report2.passed:
                        draft.status = "APPROVED"
                        draft.calculated_lexile = report2.lexile
                        report = report2
                        report.retry_count = attempt + 1
                        break

            if draft is None:
                continue

            if draft.status != "APPROVED":
                draft = self._force_safe_prose(
                    draft, config, meta.summary or meta.title
                )
                report_final = await self.agent4_linguistic_qa(
                    draft, config, key_vocabulary=vocab
                )
                if report_final and report_final.passed:
                    draft.status = "APPROVED"
                    draft.calculated_lexile = report_final.lexile

            pedagogy = await self.agent5_pedagogy(draft, config)
            if pedagogy:
                draft.annotations = pedagogy.annotations
                draft.grammar_notes = pedagogy.grammar_notes
                draft.quizzes = pedagogy.quizzes
                draft.parent_prompt = pedagogy.parent_prompt

            # Picture-book: each outline chapter == one page beat; ≤60 words/page.
            if config.render_mode == "PICTURE_BOOK":
                draft.paragraphs = [
                    self._trim_words(p, 60) for p in draft.paragraphs
                ]

            rolling, last_para = ChapterWriterAgent.extract_continuity(draft)
            chapters.append(draft)

        return chapters

    def _deterministic_rewrite(
        self,
        chapter: ChapterContent,
        report: QAReport,
        config: BookConfig,
        *,
        beat_hint: str = "",
    ) -> ChapterContent:
        """Apply NLP rewrite helpers without calling the LLM again."""
        text = "\n".join(chapter.paragraphs)

        def _eval(t: str) -> QAReport:
            from app.nlp.critic import LinguisticQACritic

            nlp = LinguisticQACritic().evaluate(t, config=config)
            return QAReport(
                passed=nlp.passed,
                lexile=nlp.lexile,
                out_of_level_words=list(nlp.out_of_level_words),
                rewrite_instructions=nlp.rewrite_instructions,
                feedback=nlp.rewrite_instructions,
                cefr_match_rate=nlp.cefr_match_rate,
                flesch_kincaid_grade=nlp.flesch_kincaid_grade or 0.0,
            )

        new_text, _ = rewrite_until_pass(
            text,
            _eval,
            max_retries=MAX_QA_RETRIES,
            render_mode=config.render_mode,
            beat_hint=beat_hint,
            title=chapter.title,
        )
        if config.render_mode == "PICTURE_BOOK":
            chapter.paragraphs = [new_text]
        else:
            parts = [p.strip() for p in new_text.split("\n") if p.strip()]
            if not parts:
                chapter.paragraphs = safe_graded_reader_paragraphs(chapter.title)
            elif len(parts) == 1:
                scrubbed = mock_simplify_text(
                    parts[0], report.out_of_level_words or []
                )
                chapter.paragraphs = [scrubbed]
                if not _eval(scrubbed).passed:
                    chapter.paragraphs = safe_graded_reader_paragraphs(chapter.title)
            else:
                chapter.paragraphs = parts
        chapter.status = "DRAFT"
        return chapter

    @staticmethod
    def _force_safe_prose(
        chapter: ChapterContent, config: BookConfig, beat_hint: str
    ) -> ChapterContent:
        if config.render_mode == "PICTURE_BOOK":
            chapter.paragraphs = [safe_picture_book_paragraph(beat_hint)]
        else:
            chapter.paragraphs = safe_graded_reader_paragraphs(chapter.title)
        chapter.status = "DRAFT"
        return chapter

    @staticmethod
    def _trim_words(text: str, limit: int) -> str:
        words = text.split()
        if len(words) <= limit:
            return text
        return " ".join(words[:limit])

    @staticmethod
    def _scrub_out_of_level(
        chapter: ChapterContent, words: list[str]
    ) -> ChapterContent:
        """Temporary rewrite helper for MOCK / heuristic QA failures."""
        cleaned = [mock_simplify_text(para, words) for para in chapter.paragraphs]
        chapter.paragraphs = cleaned
        chapter.status = "DRAFT"
        return chapter

    async def agent6_generate_character_anchor(
        self, job: "BookJob"
    ) -> Optional[str]:
        """Agent 6: Art Director — character reference sheet local path."""
        if not job.config_json:
            return None
        config = BookConfig.model_validate(json.loads(job.config_json))
        chapters_raw = json.loads(job.chapters_json) if job.chapters_json else []
        text_approved = bool(chapters_raw) and all(
            (c.get("status") == "APPROVED") for c in chapters_raw
        )
        if not text_approved:
            return None
        try:
            return await self.art_director.generate_character_anchor(
                config,
                job_id=job.id,
                text_approved=True,
            )
        except RuntimeError:
            return None

    async def agent6_batch_illustrations(
        self, job: "BookJob"
    ) -> Optional[List[IllustrationAsset]]:
        """Agent 6: batch illustrations with reference-image anchor + Vision QA.

        Must only run after all ChapterContent.status == APPROVED.
        """
        if not job.config_json or not job.character_anchor_path:
            return []
        config = BookConfig.model_validate(json.loads(job.config_json))
        chapters_raw = json.loads(job.chapters_json) if job.chapters_json else []
        chapters = [ChapterContent.model_validate(c) for c in chapters_raw]
        if not chapters:
            return []
        if not all(c.status == "APPROVED" for c in chapters):
            return []
        return await self.art_director.generate_illustrations(
            config,
            chapters,
            job_id=job.id,
            reference_image_path=job.character_anchor_path,
            text_approved=True,
            anchor_locked=True,
        )

    async def agent6_redraw_illustration(
        self,
        job: "BookJob",
        asset: IllustrationAsset,
        *,
        prompt_override: Optional[str] = None,
    ) -> Optional[IllustrationAsset]:
        """Agent 6: partial single-page redraw (preview Mode C)."""
        if not job.config_json or not job.character_anchor_path:
            return None
        config = BookConfig.model_validate(json.loads(job.config_json))
        chapters_raw = json.loads(job.chapters_json) if job.chapters_json else []
        if not chapters_raw or not all(
            c.get("status") == "APPROVED" for c in chapters_raw
        ):
            return None
        return await self.art_director.redraw_single_illustration(
            config,
            job_id=job.id,
            asset=asset,
            reference_image_path=job.character_anchor_path,
            prompt_override=prompt_override,
            text_approved=True,
            anchor_locked=True,
        )
