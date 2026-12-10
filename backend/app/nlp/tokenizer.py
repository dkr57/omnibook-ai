"""Deterministic English tokenizer (regex-based, no ML)."""

from __future__ import annotations

import re
from typing import List

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]+|[^.!?]+$", re.MULTILINE)
_VOCAB_TAG_RE = re.compile(r"</?vocab\b[^>]*>", re.IGNORECASE)

STOPWORDS = frozenset(
    """
    a an the and or but if as at by for from in into of on onto to with
    is am are was were be been being do does did done have has had
    i you he she it we they me him her us them my your his its our their
    this that these those who what which when where why how
    not no nor so than then too very just also only even still yet
    can could will would shall should may might must
    about above after again against all also always another any
    both each either enough every few many more most much other
    own same some such there here
    """.split()
)


def strip_vocab_tags(text: str) -> str:
    """Remove ``<vocab word='x'>…</vocab>`` markup before tokenization."""
    if not text:
        return ""
    return _VOCAB_TAG_RE.sub("", text)


def tokenize(text: str) -> List[str]:
    """Return lowercased alphabetic tokens from English text."""
    if not text:
        return []
    clean = strip_vocab_tags(text)
    return [m.group(0).lower() for m in _WORD_RE.finditer(clean)]


def content_tokens(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """Tokens with optional stopword filtering (for vocab matching)."""
    tokens = tokenize(text)
    if not drop_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def tokenize_content_words(text: str) -> List[str]:
    return content_tokens(text, drop_stopwords=True)


def split_sentences(text: str) -> List[str]:
    """Naïve sentence splitter for length diagnostics."""
    if not text or not text.strip():
        return []
    parts = [s.strip() for s in _SENTENCE_RE.findall(text)]
    return [p for p in parts if p]
