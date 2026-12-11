"""Agent 1: Router & Profiler — onboarding answers → BookConfig."""

from __future__ import annotations

import hashlib
from typing import Optional

from app.agents.base import GatewayBackedAgent
from app.schemas import BookConfig, OnboardingAnswers


def character_seed_for(job_id: str) -> int:
    """Stable 31-bit seed so Pollinations keeps the same character across pages."""
    digest = hashlib.sha256(job_id.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % (2**31)


# CEFR → approximate Lexile band (SPEC Agent 1)
_CEFR_LEXILE = {
    "PRE-A1": (0, 200),
    "PREA1": (0, 200),
    "A1": (200, 500),
    "A2": (500, 700),
    "B1": (700, 950),
    "B2": (950, 1150),
    "C1": (1150, 1350),
    "C2": (1350, 1600),
}

_CEFR_WORDS_PER_CHAPTER = {
    "PRE-A1": 40,
    "PREA1": 40,
    "A1": 60,
    "A2": 400,
    "B1": 600,
    "B2": 800,
    "C1": 1000,
    "C2": 1200,
}


class RouterAgent(GatewayBackedAgent):
    """Map raw wizard answers to a dual-mode ``BookConfig``."""

    def decide_render_mode(self, answers: OnboardingAnswers) -> str:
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

    def suggested_words_per_chapter(self, answers: OnboardingAnswers, mode: str) -> int:
        if mode == "PICTURE_BOOK":
            return 50
        key = answers.proficiency_value.upper().replace(" ", "")
        return _CEFR_WORDS_PER_CHAPTER.get(key, 800)

    async def route(
        self, job_id: str, answers: OnboardingAnswers
    ) -> BookConfig:
        """Produce ``BookConfig``. Heuristic first; LLM optional enrichment."""
        mode = self.decide_render_mode(answers)
        # Optional cloud enrichment (Mock returns router fixture) — non-fatal.
        try:
            await self.llm.generate_json(
                (
                    f"You are OmniBook Router. Decide render_mode for audience="
                    f"{answers.target_audience}, proficiency="
                    f"{answers.proficiency_system} {answers.proficiency_value}. "
                    "Return JSON with render_mode."
                ),
                schema_name="router",
            )
        except Exception:
            pass

        return BookConfig(
            job_id=job_id,
            target_audience=answers.target_audience,
            render_mode=mode,  # type: ignore[arg-type]
            proficiency_system=answers.proficiency_system,
            proficiency_value=answers.proficiency_value,
            learning_goal=answers.learning_goal,
            character_profile=answers.character_profile,
            art_style=answers.art_style,
            target_pages=answers.target_pages,
            character_seed=character_seed_for(job_id),
        )
