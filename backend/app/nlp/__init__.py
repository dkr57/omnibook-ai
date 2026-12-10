"""Deterministic NLP / readability engine for Agent 4 (Linguistic QA Critic)."""

from __future__ import annotations

from app.nlp.critic import LinguisticQACritic, critique_chapter, evaluate_text
from app.nlp.heuristic import evaluate as _heuristic_evaluate
from app.nlp.models import QAReport
from app.nlp.readability import compute_readability, estimate_lexile
from app.nlp.tokenizer import tokenize
from app.nlp.wordbanks import (
    allowed_words_for_cefr,
    load_cefr_bank,
    load_vocab_bank,
)
from app.schemas import BookConfig, ChapterContent
from app.schemas import QAReport as PipelineQAReport


def evaluate_chapter(
    text: str,
    *,
    proficiency_system: str = "CEFR",
    proficiency_value: str = "B2",
) -> PipelineQAReport:
    """Pipeline-facing gate used by ``LinguisticQACriticAgent``.

    Prefers the wordlist critic; falls back to the soft heuristic if banks fail.
    """
    try:
        system = (proficiency_system or "CEFR").upper()
        if system == "LEXILE":
            report = LinguisticQACritic().evaluate(
                text, target_lexile=proficiency_value
            )
        else:
            report = LinguisticQACritic().evaluate(
                text, target_cefr=proficiency_value
            )
        return PipelineQAReport(
            passed=report.passed,
            lexile=report.lexile,
            out_of_level_words=list(report.out_of_level_words),
            rewrite_instructions=report.rewrite_instructions,
            feedback=report.rewrite_instructions
            or ("Linguistic QA passed." if report.passed else "Linguistic QA failed."),
            cefr_match_rate=report.cefr_match_rate,
            flesch_kincaid_grade=report.flesch_kincaid_grade or 0.0,
            retry_count=0,
        )
    except Exception:
        return _heuristic_evaluate(
            text,
            proficiency_system=proficiency_system,
            proficiency_value=proficiency_value,
        )


def evaluate(
    text: str,
    *,
    proficiency_system: str = "CEFR",
    proficiency_value: str = "B2",
) -> PipelineQAReport:
    return evaluate_chapter(
        text,
        proficiency_system=proficiency_system,
        proficiency_value=proficiency_value,
    )


__all__ = [
    "LinguisticQACritic",
    "QAReport",
    "BookConfig",
    "ChapterContent",
    "compute_readability",
    "critique_chapter",
    "estimate_lexile",
    "evaluate",
    "evaluate_chapter",
    "evaluate_text",
    "tokenize",
    "load_cefr_bank",
    "load_vocab_bank",
    "allowed_words_for_cefr",
]
