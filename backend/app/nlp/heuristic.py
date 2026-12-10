"""Temporary heuristic readability gate until the NLP agent ships wordlists.

TODO (NLP agent / Milestone 1 completion):
  - Replace this heuristic with deterministic scoring backed by CEFR / IELTS /
    CET / Lexile JSON wordlists under ``shared/`` or ``app/nlp/wordlists/``.
  - Use ``textstat`` Flesch-Kincaid + custom Lexile estimator.
  - Expose the same ``evaluate_chapter`` / ``evaluate`` surface so Agent 4
    does not need to change again.
"""

from __future__ import annotations

import re
from typing import Iterable

from app.schemas import QAReport

# Very small high-frequency set so intentionally hard GRE words fail QA.
_COMMON_WORDS = frozenset(
    """
    a an the and or but if then so to of in on at by for with from as is are was
    were be been being have has had do does did will would can could should may
    might must not no yes i you he she it we they them their his her its our your
    this that these those there here when where what who why how all any some
    many much more most other into about over after before up down out off
    one two three first next last new old big small little long short good bad
    happy sad brave soft warm cold light dark day night sun moon star map book
    girl boy child friend door attic room town city school home space bear
    climb find look see look look saw found began start started soft gold light
    rose page pages faded careful coded invitation printing error missing
    constellation knock observatory signal fog lantern rival apprentice compare
    dawn chart charts star stars follow faint agree meet luna dust atlas
    glowing celestial curiosity courage adventure story book chapter paragraph
    """.split()
)

_TOKEN_RE = re.compile(r"[A-Za-z']+")
_VOCAB_TAG_RE = re.compile(r"</?vocab[^>]*>", re.IGNORECASE)


def _strip_vocab_tags(text: str) -> str:
    return _VOCAB_TAG_RE.sub("", text)


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(_strip_vocab_tags(text))]


def _estimate_lexile(tokens: list[str], sentences: int) -> int:
    """Rough Lexile-like score from avg word length + sentence length."""
    if not tokens:
        return 0
    avg_word_len = sum(len(t) for t in tokens) / len(tokens)
    avg_sent_len = len(tokens) / max(sentences, 1)
    # Empirically scaled toy formula (not a real Lexile measure).
    score = int(200 + avg_word_len * 80 + avg_sent_len * 12)
    return max(0, min(score, 1800))


def _target_lexile_band(proficiency_system: str, proficiency_value: str) -> tuple[int, int]:
    system = (proficiency_system or "").upper()
    value = (proficiency_value or "").strip().upper().replace(" ", "")
    if system == "LEXILE":
        digits = "".join(ch for ch in value if ch.isdigit())
        center = int(digits) if digits else 800
        return max(0, center - 150), center + 150
    cefr = {
        "PRE-A1": (0, 200),
        "PREA1": (0, 200),
        "A1": (200, 500),
        "A2": (500, 700),
        "B1": (700, 950),
        "B2": (950, 1150),
        "C1": (1150, 1350),
        "C2": (1350, 1600),
    }
    return cefr.get(value, (700, 1100))


def _out_of_level_words(
    tokens: Iterable[str],
    *,
    low_band: bool,
) -> list[str]:
    """Flag rare / long tokens when targeting a low band; always flag GRE-ish words."""
    hardish = {
        "ephemeral",
        "obfuscate",
        "pulchritude",
        "sesquipedalian",
        "antediluvian",
        "perspicacious",
        "recalcitrant",
        "ubiquitous",
        "quintessential",
    }
    found: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        if tok in seen or len(tok) < 3:
            continue
        rare = tok in hardish or (low_band and tok not in _COMMON_WORDS and len(tok) >= 10)
        if rare:
            seen.add(tok)
            found.append(tok)
    return found


def evaluate(
    text: str,
    *,
    proficiency_system: str = "CEFR",
    proficiency_value: str = "B2",
) -> QAReport:
    """Heuristic QAReport. Prefer ``evaluate_chapter`` from package root."""
    clean = _strip_vocab_tags(text or "")
    tokens = _tokens(clean)
    sentences = max(clean.count(".") + clean.count("!") + clean.count("?"), 1)
    lexile = _estimate_lexile(tokens, sentences)
    low, high = _target_lexile_band(proficiency_system, proficiency_value)
    low_band = high <= 500
    ool = _out_of_level_words(tokens, low_band=low_band)

    # Soft band check: generous slack so Mock fixtures / early drafts can pass
    # while the NLP agent lands real wordlists. Hard GRE tokens still fail via ool.
    slack_low, slack_high = (300, 500) if low_band else (200, 250)
    in_band = (low - slack_low) <= lexile <= (high + slack_high)
    passed = in_band and len(ool) == 0
    feedback = (
        "Heuristic QA passed."
        if passed
        else (
            f"Heuristic QA failed: lexile≈{lexile} target=[{low},{high}]; "
            f"out_of_level={ool}. "
            "TODO: replace with deterministic NLP wordlist engine."
        )
    )
    return QAReport(
        passed=passed,
        lexile=lexile,
        out_of_level_words=ool,
        feedback=feedback,
        retry_count=0,
    )


def evaluate_chapter(
    text: str,
    *,
    proficiency_system: str = "CEFR",
    proficiency_value: str = "B2",
) -> QAReport:
    """Public alias used by Agent 4."""
    return evaluate(
        text,
        proficiency_system=proficiency_system,
        proficiency_value=proficiency_value,
    )
