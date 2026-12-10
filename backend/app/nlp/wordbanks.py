"""Load graded word banks from ``backend/data/wordbanks/``."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Optional, Set

from app.config import BACKEND_ROOT

WORDBANKS_DIR = BACKEND_ROOT / "data" / "wordbanks"

CEFR_ORDER: List[str] = ["A1", "A2", "B1", "B2", "C1", "C2"]

CEFR_FILES = {
    "A1": "cefr_a1.json",
    "A2": "cefr_a2.json",
    "B1": "cefr_b1.json",
    "B2": "cefr_b2.json",
    "C1": "cefr_c1.json",
    "C2": "cefr_c2.json",
}

# Approximate Lexile midpoints / ceilings used for CEFR ↔ Lexile routing.
CEFR_LEXILE_RANGE: Dict[str, tuple[int, int]] = {
    "A1": (0, 300),
    "A2": (300, 500),
    "B1": (500, 800),
    "B2": (800, 1100),
    "C1": (1100, 1300),
    "C2": (1300, 1600),
}


def _load_words(path: Path) -> FrozenSet[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    words = data.get("words", [])
    return frozenset(str(w).lower() for w in words if isinstance(w, str))


@lru_cache(maxsize=1)
def load_cefr_banks() -> Dict[str, FrozenSet[str]]:
    banks: Dict[str, FrozenSet[str]] = {}
    for level, filename in CEFR_FILES.items():
        path = WORDBANKS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing CEFR wordbank: {path}")
        banks[level] = _load_words(path)
    return banks


@lru_cache(maxsize=1)
def load_ielts_core() -> FrozenSet[str]:
    return _load_words(WORDBANKS_DIR / "ielts_core.json")


@lru_cache(maxsize=1)
def load_cet4() -> FrozenSet[str]:
    return _load_words(WORDBANKS_DIR / "cet4.json")


@lru_cache(maxsize=1)
def load_cet6() -> FrozenSet[str]:
    return _load_words(WORDBANKS_DIR / "cet6.json")


@lru_cache(maxsize=1)
def load_lexile_frequency_weights() -> Dict[str, int]:
    path = WORDBANKS_DIR / "lexile_frequency_weights.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = data.get("word_band", {})
    return {str(k).lower(): int(v) for k, v in raw.items()}


def normalize_cefr(value: str) -> str:
    """Normalize proficiency strings like ``a2``, ``B1``, ``CEFR-B2`` → ``B2``."""
    raw = (value or "").strip().upper().replace("CEFR", "").replace("-", "").replace("_", "")
    for level in CEFR_ORDER:
        if level in raw:
            return level
    raise ValueError(f"Unrecognized CEFR level: {value!r}")


def parse_lexile(value: str | int) -> int:
    """Parse ``850L`` / ``850`` into an integer Lexile score."""
    if isinstance(value, int):
        return value
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if not digits:
        raise ValueError(f"Unrecognized Lexile value: {value!r}")
    return int(digits)


def cefr_from_lexile(lexile: int) -> str:
    for level in CEFR_ORDER:
        lo, hi = CEFR_LEXILE_RANGE[level]
        if lo <= lexile < hi or (level == "C2" and lexile >= lo):
            return level
    return "C2"


def lexile_target_range(proficiency_system: str, proficiency_value: str) -> tuple[int, int]:
    system = (proficiency_system or "CEFR").upper()
    if system == "LEXILE":
        mid = parse_lexile(proficiency_value)
        # ±150L tolerance window
        return (max(0, mid - 150), mid + 150)
    level = normalize_cefr(proficiency_value)
    return CEFR_LEXILE_RANGE[level]


def allowed_vocab_for_target(
    proficiency_system: str,
    proficiency_value: str,
    *,
    include_exam_banks: bool = True,
) -> FrozenSet[str]:
    """Cumulative allowed vocabulary up to the target CEFR (or Lexile-mapped CEFR)."""
    system = (proficiency_system or "CEFR").upper()
    if system == "LEXILE":
        level = cefr_from_lexile(parse_lexile(proficiency_value))
    else:
        level = normalize_cefr(proficiency_value)

    banks = load_cefr_banks()
    allowed: Set[str] = set()
    for lvl in CEFR_ORDER:
        allowed.update(banks[lvl])
        if lvl == level:
            break

    if include_exam_banks:
        # Exam banks are optional supplements for GRADED_READER / university tracks.
        if level in {"B1", "B2", "C1", "C2"}:
            allowed.update(load_cet4())
        if level in {"B2", "C1", "C2"}:
            allowed.update(load_cet6())
            allowed.update(load_ielts_core())

    return frozenset(allowed)


def word_band(word: str) -> Optional[int]:
    return load_lexile_frequency_weights().get(word.lower())


def known_bank_names() -> Iterable[str]:
    return list(CEFR_FILES.keys()) + ["IELTS_CORE", "CET4", "CET6"]


# --- Aliases expected by LinguisticQACritic / package __init__ ---

CEFR_TO_LEXILE: Dict[str, int] = {
    level: (lo + hi) // 2 for level, (lo, hi) in CEFR_LEXILE_RANGE.items()
}


def lexile_for_cefr(level: str) -> int:
    return CEFR_TO_LEXILE[normalize_cefr(level)]


def load_cefr_bank(level: str) -> FrozenSet[str]:
    return load_cefr_banks()[normalize_cefr(level)]


def load_vocab_bank(name: str) -> FrozenSet[str]:
    key = (name or "").strip().upper().replace("-", "_")
    if key in CEFR_FILES:
        return load_cefr_bank(key)
    if key in {"IELTS", "IELTS_CORE"}:
        return load_ielts_core()
    if key in {"CET4", "CET_4"}:
        return load_cet4()
    if key in {"CET6", "CET_6"}:
        return load_cet6()
    raise ValueError(f"Unknown vocab bank: {name!r}")


def allowed_words_for_cefr(level: str) -> FrozenSet[str]:
    return allowed_vocab_for_target("CEFR", level, include_exam_banks=False)


def merge_allowed(
    *,
    target_cefr: str,
    vocab_bank: Optional[Iterable[str]] = None,
    bank_name: Optional[str] = None,
) -> Set[str]:
    allowed: Set[str] = set(allowed_words_for_cefr(target_cefr))
    if bank_name:
        allowed.update(load_vocab_bank(bank_name))
    if vocab_bank:
        allowed.update(str(w).lower() for w in vocab_bank if w)
    return allowed
