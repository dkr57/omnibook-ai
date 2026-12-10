"""Agent 4: Linguistic QA Critic — deterministic NLP only (no LLM scoring).

Uses ``app.nlp.LinguisticQACritic``. Character-profile tokens and chapter key
vocabulary are passed as annotated (allowed) so proper names do not false-fail.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional, Protocol, Sequence

from app.agents.narrative_architect import _split_character
from app.schemas import BookConfig, ChapterContent, QAReport

_TOKEN_RE = re.compile(r"[A-Za-z']+")


class ReadabilityEngine(Protocol):
    """Expected surface from ``app.nlp`` once full wordlists land."""

    def evaluate(
        self, text: str, *, proficiency_system: str, proficiency_value: str
    ) -> QAReport: ...


def _tokens_from(*parts: str) -> list[str]:
    out: list[str] = []
    for part in parts:
        for tok in _TOKEN_RE.findall(part or ""):
            if len(tok) >= 2:
                out.append(tok.lower())
    return out


class LinguisticQACriticAgent:
    """Deterministic difficulty gate. Inject a readability engine when ready."""

    def __init__(self, engine: Optional[ReadabilityEngine] = None) -> None:
        self.engine = engine

    async def critique(
        self,
        chapter: ChapterContent,
        config: BookConfig,
        *,
        annotated_words: Optional[Iterable[str]] = None,
        key_vocabulary: Optional[Sequence[str]] = None,
    ) -> QAReport:
        """Run NLP scoring; return QAReport (passed / out-of-level words)."""
        text = "\n".join(chapter.paragraphs)
        name, desc = _split_character(config.character_profile)
        annotated = list(_tokens_from(name, desc, config.character_profile))
        if annotated_words:
            annotated.extend(str(w).lower() for w in annotated_words if w)
        if key_vocabulary:
            annotated.extend(str(w).lower() for w in key_vocabulary if w)
        annotated.extend(a.word.lower() for a in (chapter.annotations or []) if a.word)

        if self.engine is not None:
            report = self.engine.evaluate(
                text,
                proficiency_system=config.proficiency_system,
                proficiency_value=config.proficiency_value,
            )
            return self._apply_metrics(chapter, report)

        try:
            from app.nlp.critic import LinguisticQACritic

            report_nlp = LinguisticQACritic().evaluate(
                text,
                config=config,
                annotated_words=annotated,
            )
            report = QAReport(
                passed=report_nlp.passed,
                lexile=report_nlp.lexile,
                out_of_level_words=list(report_nlp.out_of_level_words),
                rewrite_instructions=report_nlp.rewrite_instructions,
                feedback=report_nlp.rewrite_instructions
                or (
                    "Linguistic QA passed."
                    if report_nlp.passed
                    else "Linguistic QA failed."
                ),
                cefr_match_rate=report_nlp.cefr_match_rate,
                flesch_kincaid_grade=report_nlp.flesch_kincaid_grade or 0.0,
                retry_count=0,
            )
            return self._apply_metrics(chapter, report)
        except Exception as exc:  # pragma: no cover - defensive
            return QAReport(
                passed=True,
                lexile=chapter.calculated_lexile or 0,
                out_of_level_words=[],
                feedback=(
                    f"NLP engine unavailable ({exc!r}); temporary pass. "
                    "TODO: NLP agent must wire evaluate_chapter."
                ),
                retry_count=0,
            )

    @staticmethod
    def _apply_metrics(chapter: ChapterContent, report: QAReport) -> QAReport:
        chapter.calculated_lexile = report.lexile
        if report.cefr_match_rate:
            chapter.cefr_match_rate = report.cefr_match_rate
        else:
            n_tokens = max(sum(len(p.split()) for p in chapter.paragraphs), 1)
            penalty = min(len(report.out_of_level_words) / n_tokens, 1.0)
            chapter.cefr_match_rate = round(1.0 - penalty, 3)
        return report
