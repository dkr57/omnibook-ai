"""Simple deterministic English tokenizer (regex-based, no ML)."""

from __future__ import annotations

import re
from typing import List

# Alphabetic tokens; contractions kept as one token when apostrophe-joined.
_TOKEN_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

# Minimal closed-class / ultra-high-frequency words never flagged as OOV.
STOPWORDS = frozenset(
    """
    a an the and or but if as at by for from in into of on onto to with
    is am are was were be been being do does did done have has had
    i you he she it we they me him her us them my your his its our their
    this that these those who what which when where why how
    not no nor so than then too very just also only even still yet
    can could will would shall should may might must
    """.split()
)


def tokenize(text: str) -> List[str]:
    """Return lowercased alphabetic tokens from English text."""
    if not text:
        return []
    return [m.group(0).lower() for m in _TOKEN_RE.finditer(text)]


def content_tokens(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """Tokens with optional stopword filtering (for vocab matching)."""
    tokens = tokenize(text)
    if not drop_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]
