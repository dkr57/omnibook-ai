"""Out-of-level / OOV vocabulary scanning against graded word banks."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import FrozenSet, List, Optional, Sequence, Set

from app.nlp.tokenizer import STOPWORDS, content_tokens, tokenize
from app.nlp.wordbanks import allowed_vocab_for_target, load_lexile_frequency_weights


@dataclass(frozen=True)
class VocabScanResult:
    tokens: List[str]
    content_tokens: List[str]
    in_level_words: List[str]
    out_of_level_words: List[str]
    oov_words: List[str]
    match_rate: float
    out_of_level_ratio: float
    unique_out_of_level: List[str] = field(default_factory=list)


def _stem_candidates(word: str) -> List[str]:
    """Lightweight inflection variants for bank lookup (no ML stemmer)."""
    w = word.lower()
    cands = [w]
    for suffix in ("ies", "ing", "ed", "es", "s", "ly", "er", "est"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            stem = w[: -len(suffix)]
            cands.append(stem)
            if suffix == "ies":
                cands.append(stem + "y")
            if suffix == "ing" and stem.endswith(stem[-1:] * 1) and len(stem) >= 4:
                # running -> run
                if stem[-1] == stem[-2]:
                    cands.append(stem[:-1])
            if suffix == "ed" and stem.endswith(stem[-1:]) and len(stem) >= 4:
                if stem[-1] == stem[-2]:
                    cands.append(stem[:-1])
    # rides -> ride already via -s; riding -> rid + ride via -ing
    if w.endswith("ing") and len(w) > 5:
        cands.append(w[:-3] + "e")  # riding -> ride, scrutinizing -> scrutinize
    if w.endswith("ied") and len(w) > 4:
        cands.append(w[:-3] + "y")
    if w.endswith("ed") and len(w) > 4:
        cands.append(w[:-1])  # liked -> like
    # de-duplicate preserving order
    seen: Set[str] = set()
    out: List[str] = []
    for c in cands:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def word_in_allowed(word: str, allowed: FrozenSet[str]) -> bool:
    for cand in _stem_candidates(word):
        if cand in allowed:
            return True
    return False


def scan_out_of_level(
    text: str,
    proficiency_system: str,
    proficiency_value: str,
    *,
    include_exam_banks: bool = False,
    max_report: int = 50,
) -> VocabScanResult:
    """Flag content words not covered by cumulative target vocabulary."""
    tokens = tokenize(text)
    content = content_tokens(text, drop_stopwords=True)
    allowed = allowed_vocab_for_target(
        proficiency_system,
        proficiency_value,
        include_exam_banks=include_exam_banks,
    )
    bands = load_lexile_frequency_weights()

    in_level: List[str] = []
    out_of_level: List[str] = []
    for w in content:
        if word_in_allowed(w, allowed):
            in_level.append(w)
        else:
            out_of_level.append(w)

    oov: List[str] = []
    for w in out_of_level:
        band = bands.get(w)
        if band is None or band >= 5:
            oov.append(w)

    total = len(content) or 1
    match_rate = len(in_level) / total
    out_ratio = len(out_of_level) / total

    counts = Counter(out_of_level)
    unique_sorted = sorted(
        counts.keys(),
        key=lambda w: (-counts[w], -len(w), w),
    )[:max_report]

    return VocabScanResult(
        tokens=tokens,
        content_tokens=content,
        in_level_words=in_level,
        out_of_level_words=out_of_level,
        oov_words=oov,
        match_rate=round(match_rate, 4),
        out_of_level_ratio=round(out_ratio, 4),
        unique_out_of_level=unique_sorted,
    )


def is_likely_hard_word(word: str, hard_hints: Sequence[str] | None = None) -> bool:
    w = word.lower()
    if w in STOPWORDS:
        return False
    if hard_hints and w in {h.lower() for h in hard_hints}:
        return True
    bands = load_lexile_frequency_weights()
    band = bands.get(w)
    if band is not None:
        return band >= 5
    return len(w) >= 8
