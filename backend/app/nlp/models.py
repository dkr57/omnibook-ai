"""Structured report models for linguistic QA."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class QAReport(BaseModel):
    """Output of Agent 4: Linguistic QA Critic."""

    passed: bool
    lexile: int = Field(description="Estimated Lexile measure (e.g. 850)")
    cefr_match_rate: float = Field(
        ge=0.0,
        le=1.0,
        description="Fraction of content words within target CEFR/bank",
    )
    out_of_level_words: List[str] = Field(default_factory=list)
    rewrite_instructions: str = ""
    status: Literal["APPROVED", "QA_FAILED"] = "QA_FAILED"
    flesch_kincaid_grade: Optional[float] = None
    flesch_reading_ease: Optional[float] = None
    target_cefr: Optional[str] = None
    target_lexile: Optional[int] = None


class ReadabilityScores(BaseModel):
    flesch_kincaid_grade: float
    flesch_reading_ease: float
    avg_sentence_length: float
    avg_syllables_per_word: float
    lexile: int
