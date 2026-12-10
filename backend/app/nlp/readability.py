"""Deterministic readability metrics via textstat + Lexile-style estimate.

Falls back to a local syllable counter when NLTK cmudict is unavailable
(common on locked-down / offline hosts).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Set

import textstat

from app.nlp.tokenizer import STOPWORDS, content_tokens, split_sentences, tokenize
from app.nlp.wordbanks import load_lexile_frequency_weights


@dataclass(frozen=True)
class ReadabilityScores:
    flesch_reading_ease: float
    flesch_kincaid_grade: float
    gunning_fog: float
    avg_sentence_length: float
    avg_syllables_per_word: float
    lexile: int
    lexile_estimate: int  # alias used by older callers


def count_syllables(word: str) -> int:
    """Local syllable estimate (no NLTK dependency)."""
    w = "".join(ch for ch in word.lower() if ch.isalpha())
    if not w:
        return 0
    vowels = "aeiouy"
    count = 0
    prev_vowel = False
    for ch in w:
        is_vowel = ch in vowels
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel
    if w.endswith("e") and count > 1:
        count -= 1
    if w.endswith("le") and len(w) > 2 and w[-3] not in vowels:
        count += 1
    return max(count, 1)


def _local_metrics(text: str) -> tuple[float, float, float, float, float]:
    """Return (fre, fk, fog, asl, asw) using local syllable counting."""
    tokens = tokenize(text)
    sentences = split_sentences(text)
    n_words = max(len(tokens), 1)
    n_sents = max(len(sentences), 1)
    n_syll = sum(count_syllables(t) for t in tokens)
    asl = n_words / n_sents
    asw = n_syll / n_words
    # Flesch Reading Ease
    fre = 206.835 - 1.015 * asl - 84.6 * asw
    # Flesch–Kincaid Grade Level
    fk = 0.39 * asl + 11.8 * asw - 15.59
    # Approximate Gunning Fog (complex ≈ 3+ syllables)
    complex_words = sum(1 for t in tokens if count_syllables(t) >= 3)
    fog = 0.4 * (asl + 100.0 * complex_words / n_words)
    return fre, fk, fog, asl, asw


def _safe_float(fn, text: str, default: float = 0.0) -> float:
    try:
        value = fn(text)
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def estimate_lexile(text: str) -> int:
    """Heuristic Lexile-style estimate (deterministic, no external API).

    Combines Flesch-Kincaid grade with vocabulary-band rarity so GRE-heavy
    passages score well above low CEFR / Lexile targets.
    """
    tokens = tokenize(text)
    if not tokens:
        return 0

    _, fk, _, asl, asw = _local_metrics(text)
    # Prefer local FK so missing cmudict does not collapse the score to ~100.
    fk_textstat = _safe_float(textstat.flesch_kincaid_grade, text, -1.0)
    if fk_textstat >= 0:
        fk = max(fk, fk_textstat)

    base = fk * 100.0 + 80.0 + max(0.0, asl - 12.0) * 15.0

    bands = load_lexile_frequency_weights()
    content = content_tokens(text, drop_stopwords=True) or tokens

    def _fallback_band(tok: str) -> int:
        # Unknown short/common-looking tokens stay low-band; long rare words climb.
        if len(tok) <= 5:
            return 1
        if len(tok) <= 7:
            return 2
        if len(tok) >= 10:
            return 6
        return 4

    if bands:
        scores = [bands.get(t, _fallback_band(t)) for t in content]
        avg_band = sum(scores) / len(scores)
        vocab_bump = max(0.0, (avg_band - 2.0) * 160.0)
        # Only penalize truly long unknowns (GRE-ish), not missing kids words.
        rare_unknown = [
            t for t in content if t not in bands and (len(t) >= 8 or count_syllables(t) >= 3)
        ]
        vocab_bump += (len(rare_unknown) / len(content)) * 450.0
    else:
        long_ratio = sum(1 for t in content if len(t) >= 8) / len(content)
        vocab_bump = long_ratio * 700.0

    # Syllable density bump for sesquipedalian GRE prose
    vocab_bump += max(0.0, asw - 1.5) * 200.0

    estimate = int(round(base + vocab_bump))
    # Cap obviously easy prose (low FK + short sentences) so picture-book
    # fixtures are not inflated by incomplete frequency tables.
    if fk < 3.0 and asl <= 14:
        estimate = min(estimate, int(180 + fk * 90 + max(0.0, asl - 8.0) * 12))
    return max(0, min(2000, estimate))


def compute_readability(text: str) -> ReadabilityScores:
    """Compute Flesch-Kincaid family metrics + Lexile-style estimate."""
    text = (text or "").strip()
    if not text:
        return ReadabilityScores(0.0, 0.0, 0.0, 0.0, 0.0, 0, 0)

    fre_l, fk_l, fog_l, asl_l, asw_l = _local_metrics(text)
    fre = _safe_float(textstat.flesch_reading_ease, text, fre_l)
    fk = _safe_float(textstat.flesch_kincaid_grade, text, fk_l)
    fog = _safe_float(textstat.gunning_fog, text, fog_l)
    # textstat deprecated avg_sentence_length in favor of words_per_sentence
    asl_fn = getattr(textstat, "words_per_sentence", None) or textstat.avg_sentence_length
    asl = _safe_float(asl_fn, text, asl_l)
    asw = _safe_float(textstat.avg_syllables_per_word, text, asw_l)

    # If textstat returned zeros because cmudict failed, keep local values.
    if fre == 0.0 and fk == 0.0 and fre_l != 0.0:
        fre, fk, fog, asl, asw = fre_l, fk_l, fog_l, asl_l, asw_l

    lexile = estimate_lexile(text)
    return ReadabilityScores(
        flesch_reading_ease=round(fre, 2),
        flesch_kincaid_grade=round(fk, 2),
        gunning_fog=round(fog, 2),
        avg_sentence_length=round(asl, 2),
        avg_syllables_per_word=round(asw, 3),
        lexile=lexile,
        lexile_estimate=lexile,
    )


# Back-compat alias
analyze_readability = compute_readability


def _lemma_candidates(word: str) -> List[str]:
    w = word.lower()
    cands = {w}
    if len(w) > 4 and w.endswith("ies"):
        cands.add(w[:-3] + "y")
    if len(w) > 5 and w.endswith("ing"):
        stem = w[:-3]
        cands.add(stem)
        if stem.endswith(stem[-1:] * 1) and len(stem) >= 2 and stem[-1] == stem[-2]:
            cands.add(stem[:-1])
        cands.add(stem + "e")
    if len(w) > 4 and w.endswith("ed"):
        stem = w[:-2]
        cands.add(stem)
        cands.add(stem + "e")
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            cands.add(stem[:-1])
    if len(w) > 4 and w.endswith("es"):
        cands.add(w[:-2])
        cands.add(w[:-1])
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        cands.add(w[:-1])
    return list(cands)


def scan_out_of_level_words(text: str, allowed: Iterable[str]) -> Dict[str, object]:
    """Compare content words against an allowed set; return match diagnostics."""
    allowed_set: Set[str] = {w.lower() for w in allowed}
    content = content_tokens(text, drop_stopwords=True)
    if not content:
        return {
            "out_of_level_words": [],
            "cefr_match_rate": 1.0,
            "in_level_words": [],
        }

    ool: List[str] = []
    in_level: List[str] = []
    seen: Set[str] = set()
    matched = 0
    for tok in content:
        if tok in STOPWORDS:
            continue
        if any(c in allowed_set for c in _lemma_candidates(tok)):
            in_level.append(tok)
            matched += 1
        else:
            if tok not in seen:
                ool.append(tok)
                seen.add(tok)

    rate = matched / max(len(content), 1)
    return {
        "out_of_level_words": ool,
        "cefr_match_rate": round(rate, 4),
        "in_level_words": in_level,
    }
