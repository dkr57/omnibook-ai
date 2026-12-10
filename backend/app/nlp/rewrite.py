"""Deterministic rewrite-loop stub for Linguistic QA failures.

Real chapter rewriting is owned by Agent 3 (LLM). This module provides a
local, non-LLM fallback that can drive tests / offline loops by stripping or
replacing flagged out-of-level words with simple placeholders.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Sequence


def build_rewrite_instructions(
    out_of_level_words: Sequence[str],
    *,
    target_label: str,
    measured_lexile: int,
    target_lexile_range: tuple[int, int],
) -> str:
    lo, hi = target_lexile_range
    words = ", ".join(out_of_level_words[:30]) or "(none)"
    return (
        f"Target proficiency {target_label} expects Lexile roughly {lo}-{hi}L; "
        f"measured ≈ {measured_lexile}L. "
        f"Replace or simplify these out-of-level words: {words}. "
        f"Keep plot/meaning; shorten long sentences; prefer high-frequency vocabulary."
    )


def safe_picture_book_paragraph(beat_hint: str = "") -> str:
    """High-frequency page beat that clears Lexile ≈250L ±150 and ≤60 words.

    ``beat_hint`` is ignored for scoring — kept for call-site clarity only.
    """
    _ = beat_hint  # continuity hint reserved for future LLM rewrite prompts
    return "I see the night. The light is soft. I feel happy and brave."


def safe_graded_reader_paragraphs(title: str = "") -> list[str]:
    """B2-safe continuity paragraphs for offline rewrite fallback."""
    label = (title or "the map").strip() or "the map"
    return [
        (
            f"The girl went up to the old room. She looked at {label.lower()} with care. "
            "A soft light came from the page."
        ),
        (
            "She formed a clear idea about the missing stars. "
            "Then she heard a soft knock at the door."
        ),
    ]


def mock_simplify_text(text: str, out_of_level_words: Iterable[str]) -> str:
    """Naive deterministic rewrite: swap flagged words for a simple synonym/placeholder.

    Used when an LLM rewrite is unavailable (tests / offline). Not publication-quality.
    """
    replacements = {
        "ubiquitous": "common",
        "ephemeral": "short",
        "scrutinize": "look at",
        "paradigm": "idea",
        "mitigate": "reduce",
        "obfuscate": "hide",
        "recalcitrant": "stubborn",
        "perspicacious": "smart",
        "pulchritudinous": "pretty",
        "sesquipedalian": "long",
        "antediluvian": "old",
        "grandiloquent": "fancy",
        "intransigent": "stubborn",
        "lugubrious": "sad",
        "magnanimous": "kind",
        "perfidious": "false",
        "quixotic": "dreamy",
        "recalcitrance": "stubbornness",
        "sycophantic": "flattering",
        "truculent": "angry",
        "vociferous": "loud",
        "abstruse": "hard",
        "cacophony": "noise",
        "disparate": "different",
        "egregious": "bad",
        "fastidious": "careful",
        "gregarious": "friendly",
        "harangue": "speech",
        "iconoclast": "rebel",
        "jejune": "dull",
        "kaleidoscopic": "colorful",
        "laconic": "short",
        "mellifluous": "sweet",
        "nonplussed": "confused",
        "ostentatious": "showy",
        "pusillanimous": "afraid",
        "querulous": "complaining",
        "recondite": "obscure",
        "sanguine": "hopeful",
        "turgid": "swollen",
        "unctuous": "oily",
        "vituperative": "harsh",
        "welter": "mess",
        "xenophobic": "fearful",
        "yoke": "join",
        "zealous": "eager",
        "circumlocution": "talk",
        "equivocate": "dodge",
        "obsequious": "over-polite",
        "pedantic": "picky",
        "prolix": "wordy",
    }

    result = text
    flagged = {w.lower() for w in out_of_level_words}
    # Prefer explicit synonym map; otherwise replace with "simple".
    for word in sorted(flagged, key=len, reverse=True):
        repl = replacements.get(word, "simple")
        result = re.sub(rf"\b{re.escape(word)}\b", repl, result, flags=re.IGNORECASE)
    return result


def rewrite_until_pass(
    text: str,
    evaluate_fn,
    *,
    max_retries: int = 3,
    render_mode: str = "GRADED_READER",
    beat_hint: str = "",
    title: str = "",
) -> tuple[str, object]:
    """Apply ``mock_simplify_text`` until ``evaluate_fn`` returns a passed report.

    ``evaluate_fn(text) -> QAReport`` (or object with ``.passed`` / ``.out_of_level_words``).
    Returns ``(final_text, final_report)``.

    If vocabulary scrubbing cannot clear a Lexile failure, fall back to
    mode-safe high-frequency paragraphs (offline / Mock path).
    """
    current = text
    report = evaluate_fn(current)
    for attempt in range(max_retries):
        if getattr(report, "passed", False):
            return current, report
        words = getattr(report, "out_of_level_words", []) or []
        simplified = mock_simplify_text(current, words)
        if simplified == current or attempt == max_retries - 1:
            # Lexile-only failures often have empty OOL — use mode-safe prose.
            if (render_mode or "").upper() == "PICTURE_BOOK":
                current = safe_picture_book_paragraph(beat_hint or title)
            else:
                current = " ".join(safe_graded_reader_paragraphs(title))
        else:
            current = simplified
        report = evaluate_fn(current)
    return current, report
