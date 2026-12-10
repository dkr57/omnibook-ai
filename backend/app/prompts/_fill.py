"""Shared {{placeholder}} filler for OmniBook prompt templates."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping


_PLACEHOLDER_RE = re.compile(r"\{\{(\w+)\}\}")


def to_prompt_value(value: Any) -> str:
    """Serialize a value for injection into a prompt string."""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value)


def fill_template(template: str, values: Mapping[str, Any]) -> str:
    """Replace every ``{{key}}`` with the corresponding value.

    Unknown placeholders are left intact so callers can spot missing keys.
    """

    def _repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            return match.group(0)
        return to_prompt_value(values[key])

    return _PLACEHOLDER_RE.sub(_repl, template)


def mode_for_prompt(render_mode: str) -> str:
    """Map SPEC render_mode to prompt vocabulary (ACADEMIC_READER)."""
    if render_mode in ("GRADED_READER", "ACADEMIC_READER"):
        return "ACADEMIC_READER"
    return "PICTURE_BOOK"
