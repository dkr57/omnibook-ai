"""Self-contained HTML print renderer for Playwright PDF compilation.

Tests and CI must not depend on Next.js ``/print/{job_id}``. This module
builds a print-ready HTML document from ``BookPayload`` with embedded images
(base64) so Chromium can open a local ``file://`` URL offline.
"""

from __future__ import annotations

import base64
import html
import mimetypes
from pathlib import Path
from typing import Optional

from app.schemas import BookPayload, ChapterContent, IllustrationAsset

PRINT_CSS = """
@page {
  size: A4;
  margin: 0;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  color: #1a1a1a;
  background: #fff;
  font-family: "Georgia", "Times New Roman", serif;
  font-size: 12pt;
  line-height: 1.55;
}
/* Exact A4 box per section — Chromium page-break is reliable with fixed size
   and zero @page margin (padding lives inside the box). */
.page {
  display: block;
  width: 210mm;
  height: 297mm;
  overflow: hidden;
  padding: 18mm 16mm 20mm 16mm;
  margin: 0;
  page-break-after: always;
  break-after: page;
}
.page:last-child {
  page-break-after: auto;
  break-after: auto;
}
.page-inner {
  height: 100%;
  overflow: hidden;
}
.page-inner.centered {
  text-align: center;
  padding-top: 28mm;
}
h1.title {
  font-size: 28pt;
  margin: 0.4em 0;
  font-weight: 600;
}
h2 {
  font-size: 18pt;
  margin: 0 0 0.6em;
  page-break-after: avoid;
  break-after: avoid;
}
.subtitle { color: #555; font-size: 12pt; margin: 0.3em 0 1.2em; }
.badge {
  display: inline-block;
  border: 1px solid #3d6b4f;
  color: #3d6b4f;
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 9pt;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.brand {
  font-size: 9pt;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #3d6b4f;
}
.cover-art, .chapter-art {
  display: block;
  max-width: 100%;
  max-height: 120mm;
  margin: 12pt auto;
  page-break-inside: avoid;
  break-inside: avoid;
}
.toc ol {
  width: 80%;
  margin: 0 auto;
  text-align: left;
  padding-left: 1.2em;
}
.toc li {
  margin: 0.55em 0;
  border-bottom: 1px dotted #ccc;
  padding-bottom: 0.35em;
}
.chapter-body p {
  margin: 0 0 0.85em;
  orphans: 3;
  widows: 3;
}
.sidebar {
  margin-top: 1.2em;
  padding: 10pt 12pt;
  border-left: 3px solid #3d6b4f;
  background: #f7faf8;
  font-size: 10pt;
  page-break-inside: avoid;
  break-inside: avoid;
}
.parent-prompt {
  margin-top: 1.4em;
  padding: 10pt 12pt;
  border: 1px solid #e0d7c8;
  background: #fbf8f2;
  font-size: 10.5pt;
  page-break-inside: avoid;
  break-inside: avoid;
}
.meta { color: #666; font-size: 10pt; }
"""


def _escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def _file_to_data_uri(path: str | Path | None) -> Optional[str]:
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    mime, _ = mimetypes.guess_type(str(p))
    mime = mime or "image/png"
    encoded = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _illustration_for_chapter(
    illustrations: list[IllustrationAsset], chapter_index: int
) -> Optional[IllustrationAsset]:
    matches = [a for a in illustrations if a.chapter_index == chapter_index]
    if not matches:
        matches = [a for a in illustrations if a.page_number == chapter_index]
    return matches[0] if matches else None


def _mode_badge(payload: BookPayload) -> str:
    cfg = payload.config
    if not cfg:
        return "OmniBook"
    lexile = ""
    if payload.chapters:
        vals = [c.calculated_lexile for c in payload.chapters if c.calculated_lexile]
        if vals:
            lexile = f" · Lexile {sum(vals) // len(vals)}L"
    return (
        f"{cfg.render_mode.replace('_', ' ')} · "
        f"{cfg.proficiency_system} {cfg.proficiency_value}{lexile}"
    )


def _chapter_html(
    chapter: ChapterContent,
    illustration: Optional[IllustrationAsset],
    *,
    render_mode: str,
) -> str:
    art = ""
    if illustration:
        uri = _file_to_data_uri(illustration.image_local_path)
        if uri:
            art = (
                f'<img class="chapter-art" src="{uri}" '
                f'alt="Chapter {chapter.chapter_index} illustration" />'
            )

    paras = "".join(f"<p>{_escape(p)}</p>" for p in chapter.paragraphs if p.strip())

    extras = ""
    if render_mode == "GRADED_READER":
        notes = []
        for ann in chapter.annotations[:8]:
            notes.append(
                f"<li><strong>{_escape(ann.word)}</strong> "
                f"({_escape(ann.phonetic)}) — {_escape(ann.definition_cn)}</li>"
            )
        if notes:
            extras += (
                '<aside class="sidebar"><strong>Vocabulary</strong>'
                f"<ul>{''.join(notes)}</ul></aside>"
            )
        if chapter.grammar_notes:
            g = "".join(f"<li>{_escape(n)}</li>" for n in chapter.grammar_notes[:4])
            extras += (
                '<aside class="sidebar"><strong>Grammar</strong>'
                f"<ul>{g}</ul></aside>"
            )
        if chapter.quizzes:
            q_bits = []
            for qi, q in enumerate(chapter.quizzes[:3], start=1):
                opts = "".join(
                    f"<li>{_escape(o)}</li>" for o in (q.options or [])[:4]
                )
                q_bits.append(
                    f"<p><strong>Q{qi}.</strong> {_escape(q.question)}</p>"
                    f"<ol type='A'>{opts}</ol>"
                )
            extras += (
                '<aside class="sidebar"><strong>Comprehension</strong>'
                f"{''.join(q_bits)}</aside>"
            )
    elif chapter.parent_prompt:
        extras = (
            f'<aside class="parent-prompt"><strong>Talk together</strong> — '
            f"{_escape(chapter.parent_prompt)}</aside>"
        )

    return f"""
<section class="page chapter" data-chapter="{chapter.chapter_index}">
  <div class="page-inner">
    <h2>Chapter {chapter.chapter_index}. {_escape(chapter.title)}</h2>
    {art}
    <div class="chapter-body">{paras}</div>
    {extras}
  </div>
</section>
"""


def render_print_html(payload: BookPayload) -> str:
    """Build a full print document: cover, half-title, TOC, chapters, back."""
    outline = payload.outline
    config = payload.config
    title = (outline.book_title if outline else None) or "OmniBook Custom Reader"
    subtitle = (outline.subtitle if outline else None) or (
        config.learning_goal if config else ""
    )
    badge = _mode_badge(payload)
    cover_uri = None
    if payload.illustrations:
        cover_uri = _file_to_data_uri(payload.illustrations[0].image_local_path)
    if not cover_uri and payload.character_anchor_path:
        cover_uri = _file_to_data_uri(payload.character_anchor_path)

    cover_img = (
        f'<img class="cover-art" src="{cover_uri}" alt="Cover art" />'
        if cover_uri
        else '<div class="cover-art" style="width:90mm;height:120mm;border:1px solid #ccc;"></div>'
    )

    toc_items = []
    for ch in payload.chapters:
        toc_items.append(
            f"<li><span>{_escape(ch.title)}</span>"
            f'<span class="meta"> · Ch. {ch.chapter_index}</span></li>'
        )
    toc_html = "".join(toc_items) or "<li>Contents forthcoming</li>"

    mode = config.render_mode if config else "GRADED_READER"
    chapter_pages = "".join(
        _chapter_html(
            ch,
            _illustration_for_chapter(payload.illustrations, ch.chapter_index),
            render_mode=mode,
        )
        for ch in payload.chapters
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{_escape(title)} — print</title>
  <style>{PRINT_CSS}</style>
</head>
<body data-job-id="{_escape(payload.job_id)}">
  <section class="page cover">
    <div class="page-inner centered">
      <p class="brand">OmniBook AI</p>
      <h1 class="title">{_escape(title)}</h1>
      <p class="subtitle">{_escape(subtitle)}</p>
      {cover_img}
      <p class="badge">{_escape(badge)}</p>
    </div>
  </section>

  <section class="page half-title">
    <div class="page-inner centered">
      <p class="brand">Custom edition</p>
      <h1 class="title">{_escape(title)}</h1>
      <p class="subtitle">{_escape(subtitle)}</p>
      <p class="badge">{_escape(badge)}</p>
      <p class="meta">Job {_escape(payload.job_id)}</p>
    </div>
  </section>

  <section class="page toc">
    <div class="page-inner centered">
      <h2>Contents</h2>
      <ol>{toc_html}</ol>
    </div>
  </section>

  {chapter_pages}

  <section class="page back">
    <div class="page-inner centered">
      <p class="brand">OmniBook AI</p>
      <p class="subtitle">Printed with cloud-native agents · zero local models</p>
      <p class="meta">Job {_escape(payload.job_id)}</p>
    </div>
  </section>
</body>
</html>
"""


def expected_min_page_count(payload: BookPayload) -> int:
    """Cover + half-title + TOC + one page per chapter + back cover."""
    n_chapters = max(len(payload.chapters), 1)
    return 3 + n_chapters + 1  # cover, half-title, toc, chapters, back


def write_print_html(payload: BookPayload, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(render_print_html(payload), encoding="utf-8")
    return dest
