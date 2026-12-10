"""Agent 5: Pedagogy Designer — study companion or parent Q&A."""

from __future__ import annotations

from typing import Optional, Sequence

from app.agents.base import GatewayBackedAgent
from app.agents.narrative_architect import _split_character
from app.prompts import build_picture_book_qa_prompt, build_study_companion_prompt
from app.schemas import (
    BookConfig,
    ChapterContent,
    PedagogyData,
    QuizQuestion,
    WordAnnotation,
)


class PedagogyDesignerAgent(GatewayBackedAgent):
    """Academic exercises (Prompt 3) or PICTURE_BOOK parent prompts."""

    async def design(
        self,
        chapter: ChapterContent,
        config: BookConfig,
        *,
        assigned_vocab: Optional[Sequence[str]] = None,
    ) -> PedagogyData:
        text = "\n".join(chapter.paragraphs)
        name, desc = _split_character(config.character_profile)
        vocab = list(assigned_vocab) if assigned_vocab is not None else [
            a.word for a in chapter.annotations
        ]
        # Pull TARGET words from inline <vocab> tags when annotations are empty.
        if not vocab:
            import re

            vocab = re.findall(
                r"<vocab\s+word=['\"]([^'\"]+)['\"]>", text, flags=re.IGNORECASE
            )

        if config.render_mode == "PICTURE_BOOK":
            prompt = build_picture_book_qa_prompt(
                target_audience=config.target_audience,
                proficiency_scale=config.proficiency_system,
                proficiency_value=config.proficiency_value,
                learning_goal=config.learning_goal,
                character_name=name,
                character_description=desc,
                chapter_title=chapter.title,
                chapter_full_text=text,
            )
            raw = await self.llm.generate_json(prompt, schema_name="picture_book_qa")
            return PedagogyData(
                annotations=[],
                grammar_notes=[],
                quizzes=[],
                parent_prompt=str(raw.get("parent_prompt") or ""),
            )

        prompt = build_study_companion_prompt(
            proficiency_scale=config.proficiency_system,
            proficiency_value=config.proficiency_value,
            chapter_full_text=text,
            assigned_vocab=vocab,
        )
        raw = await self.llm.generate_json(prompt, schema_name="pedagogy")
        return self._to_pedagogy(raw, text)

    def _to_pedagogy(self, raw: dict, chapter_text: str) -> PedagogyData:
        annotations: list[WordAnnotation] = []
        for card in raw.get("vocab_cards") or []:
            annotations.append(
                WordAnnotation(
                    word=str(card.get("word") or ""),
                    phonetic=str(card.get("phonetic") or ""),
                    pos=str(card.get("pos") or ""),
                    definition_cn=str(
                        card.get("zh_meaning") or card.get("definition_cn") or ""
                    ),
                    context_sentence=str(
                        card.get("context_sentence")
                        or chapter_text.split(".")[0][:200]
                    ),
                    level_tag="TARGET",
                )
            )

        grammar_notes = [
            f"{g.get('sentence', '')} — {g.get('analysis', '')}".strip(" —")
            if isinstance(g, dict)
            else str(g)
            for g in (raw.get("grammar_spotlight") or [])
        ]

        quizzes: list[QuizQuestion] = []
        for ex in raw.get("exercises") or []:
            options = list(ex.get("options") or [])
            correct = ex.get("correct_answer")
            if isinstance(correct, int):
                correct_index = correct
            elif correct in options:
                correct_index = options.index(correct)
            else:
                correct_index = 0
            quizzes.append(
                QuizQuestion(
                    question=str(ex.get("question") or ""),
                    options=options or ["A", "B", "C", "D"],
                    correct_index=correct_index,
                    explanation=str(ex.get("explanation") or ""),
                )
            )

        return PedagogyData(
            annotations=annotations,
            grammar_notes=grammar_notes,
            quizzes=quizzes,
            parent_prompt=None,
        )
