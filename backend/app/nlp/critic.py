"""Agent 4 — Linguistic QA Critic (deterministic Python gate, no LLM scoring)."""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Union

import re

from app.nlp.models import QAReport
from app.nlp.readability import compute_readability
from app.nlp.scanner import scan_out_of_level, word_in_allowed
from app.nlp.tokenizer import split_sentences, tokenize
from app.nlp.wordbanks import (
    CEFR_TO_LEXILE,
    allowed_vocab_for_target,
    cefr_from_lexile,
    lexile_for_cefr,
    merge_allowed,
    parse_lexile,
)
from app.schemas import BookConfig, ChapterContent

_VOCAB_WORD_RE = re.compile(
    r"<vocab\s+word=['\"]([^'\"]+)['\"]>", re.IGNORECASE
)

DEFAULT_MIN_MATCH_RATE = 0.85
DEFAULT_LEXILE_TOLERANCE = 150


def _as_text(chapter: Union[ChapterContent, str, Sequence[str]]) -> str:
    if isinstance(chapter, str):
        return chapter
    if isinstance(chapter, ChapterContent):
        return "\n".join(chapter.paragraphs or [])
    return "\n".join(str(p) for p in chapter)


class LinguisticQACritic:
    """Deterministic difficulty gate used by tests and Agent hooks."""

    def __init__(
        self,
        *,
        min_match_rate: float = DEFAULT_MIN_MATCH_RATE,
        lexile_tolerance: int = DEFAULT_LEXILE_TOLERANCE,
    ) -> None:
        self.min_match_rate = min_match_rate
        self.lexile_tolerance = lexile_tolerance

    def evaluate(
        self,
        text: Union[ChapterContent, str, Sequence[str]],
        config: Optional[BookConfig] = None,
        *,
        target_cefr: Optional[str] = None,
        target_lexile: Optional[Union[int, str]] = None,
        proficiency_system: Optional[str] = None,
        proficiency_value: Optional[str] = None,
        vocab_bank: Optional[Iterable[str]] = None,
        bank_name: Optional[str] = None,
        annotated_words: Optional[Iterable[str]] = None,
        retry_count: int = 0,
    ) -> QAReport:
        raw = _as_text(text)

        if target_cefr is None and target_lexile is None and config is not None:
            if (config.proficiency_system or "").upper() == "LEXILE":
                target_lexile = config.proficiency_value
            else:
                target_cefr = config.proficiency_value
        if target_cefr is None and target_lexile is None:
            system = (proficiency_system or "CEFR").upper()
            value = proficiency_value or "A2"
            if system == "LEXILE":
                target_lexile = value
            else:
                target_cefr = value

        target_cefr_norm = target_cefr.upper().strip() if target_cefr else None
        lexile_target = self._parse_lexile(target_lexile)

        if target_cefr_norm is None and lexile_target is not None:
            target_cefr_norm = cefr_from_lexile(lexile_target)
        if lexile_target is None and target_cefr_norm is not None:
            lexile_target = lexile_for_cefr(target_cefr_norm)
        if target_cefr_norm is None:
            target_cefr_norm = "A2"
        if lexile_target is None:
            lexile_target = CEFR_TO_LEXILE["A2"]

        allowed = set(
            allowed_vocab_for_target(
                "CEFR",
                target_cefr_norm,
                include_exam_banks=target_cefr_norm in {"B1", "B2", "C1", "C2"},
            )
        )
        allowed |= merge_allowed(
            target_cefr=target_cefr_norm,
            vocab_bank=vocab_bank,
            bank_name=bank_name,
        )
        annotated = {w.lower().strip() for w in (annotated_words or []) if w}
        # Intentionally embedded target lemmas from chapter markup / outline.
        annotated.update(m.group(1).lower() for m in _VOCAB_WORD_RE.finditer(raw))
        allowed |= annotated

        scores = compute_readability(raw)
        scan = scan_out_of_level(
            raw, "CEFR", target_cefr_norm, include_exam_banks=False
        )
        content = scan.content_tokens
        allowed_fs = frozenset(allowed)
        if content:
            matched = sum(1 for t in content if word_in_allowed(t, allowed_fs))
            match_rate = matched / len(content)
            ool: List[str] = []
            seen = set()
            for t in content:
                if not word_in_allowed(t, allowed_fs) and t not in seen:
                    ool.append(t)
                    seen.add(t)
        else:
            match_rate = 1.0
            ool = []

        lexile_ok = scores.lexile <= lexile_target + self.lexile_tolerance
        vocab_ok = match_rate >= self.min_match_rate and len(ool) == 0
        if target_cefr_norm in ("A1", "A2") and ool:
            vocab_ok = False

        passed = bool(raw.strip()) and lexile_ok and vocab_ok
        status = "APPROVED" if passed else "QA_FAILED"
        instructions = ""
        if not passed:
            instructions = self._build_rewrite_instructions(
                text=raw,
                ool=ool,
                measured_lexile=scores.lexile,
                target_lexile=lexile_target,
                target_cefr=target_cefr_norm,
                match_rate=match_rate,
                fk=scores.flesch_kincaid_grade,
            )

        return QAReport(
            passed=passed,
            lexile=scores.lexile,
            cefr_match_rate=round(match_rate, 4),
            out_of_level_words=ool,
            rewrite_instructions=instructions,
            status=status,  # type: ignore[arg-type]
            flesch_kincaid_grade=scores.flesch_kincaid_grade,
            flesch_reading_ease=scores.flesch_reading_ease,
            target_cefr=target_cefr_norm,
            target_lexile=lexile_target,
        )

    def rewrite_loop_interface(
        self,
        text: str,
        *,
        target_cefr: str = "A2",
        target_lexile: Optional[Union[int, str]] = None,
        max_attempts: int = 3,
        rewriter=None,
    ) -> QAReport:
        report = self.evaluate(
            text, target_cefr=target_cefr, target_lexile=target_lexile
        )
        if rewriter is None or report.passed:
            return report

        current = text
        for _ in range(max(0, max_attempts - 1)):
            current = rewriter(current, report)
            report = self.evaluate(
                current, target_cefr=target_cefr, target_lexile=target_lexile
            )
            if report.passed:
                break
        return report

    @staticmethod
    def _parse_lexile(value: Optional[Union[int, str]]) -> Optional[int]:
        if value is None:
            return None
        if isinstance(value, int):
            return value
        try:
            return parse_lexile(value)
        except ValueError:
            return None

    @staticmethod
    def _build_rewrite_instructions(
        *,
        text: str,
        ool: Sequence[str],
        measured_lexile: int,
        target_lexile: int,
        target_cefr: str,
        match_rate: float,
        fk: float,
    ) -> str:
        sentences = split_sentences(text)
        long_sents = [s for s in sentences if len(tokenize(s)) > 20]
        parts = [
            f"QA_FAILED: text difficulty exceeds target {target_cefr} "
            f"(~{target_lexile}L). Measured Lexile≈{measured_lexile}L, "
            f"Flesch-Kincaid grade={fk}, CEFR match rate={match_rate:.2%}.",
            "Rewrite only the over-hard sentences; keep plot continuity.",
        ]
        if ool:
            preview = ", ".join(ool[:25])
            more = f" (+{len(ool) - 25} more)" if len(ool) > 25 else ""
            parts.append(
                f"Replace or gloss these out-of-level words: {preview}{more}."
            )
        if measured_lexile > target_lexile:
            parts.append(
                f"Shorten sentences and prefer high-frequency {target_cefr}-level "
                f"vocabulary so estimated Lexile falls to ≤ "
                f"{target_lexile + DEFAULT_LEXILE_TOLERANCE}L."
            )
        if long_sents:
            parts.append(
                f"{len(long_sents)} sentence(s) exceed 20 words; split or simplify them."
            )
        return " ".join(parts)


def evaluate_text(
    text: str,
    *,
    target_cefr: str = "A2",
    target_lexile: Optional[Union[int, str]] = None,
    vocab_bank: Optional[Iterable[str]] = None,
    proficiency_system: Optional[str] = None,
    proficiency_value: Optional[str] = None,
) -> QAReport:
    if proficiency_system and proficiency_value and target_lexile is None and target_cefr == "A2":
        if proficiency_system.upper() == "LEXILE":
            return LinguisticQACritic().evaluate(text, target_lexile=proficiency_value)
        return LinguisticQACritic().evaluate(
            text, target_cefr=proficiency_value, vocab_bank=vocab_bank
        )
    return LinguisticQACritic().evaluate(
        text,
        target_cefr=target_cefr,
        target_lexile=target_lexile,
        vocab_bank=vocab_bank,
    )


def critique_chapter(
    chapter: Union[ChapterContent, str, Sequence[str]],
    config: Optional[BookConfig] = None,
    **kwargs,
) -> QAReport:
    return LinguisticQACritic().evaluate(chapter, config=config, **kwargs)
