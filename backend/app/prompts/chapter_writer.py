"""Prompt 2 — Rolling-Context Chapter Writer."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from app.prompts._fill import fill_template, to_prompt_value

TEMPLATE = """# Role
You are a bestselling author specializing in graded readers and immersive educational fiction.

# Global Book Bible
- Book Title: {{book_title}}
- World Bible: {{world_building_bible}}
- Character: {{character_name}} ({{character_description}})
- Target Proficiency: {{proficiency_scale}} {{proficiency_value}} (STRICTLY adhere to sentence length, syntactic complexity, and vocabulary frequency for this level).

# Continuity Context (CRITICAL)
- Story Summary So Far: {{previous_chapter_summary}}
- Exact Ending of Previous Chapter (Continue seamlessly from here): "{{last_paragraph_of_previous_chapter}}"

# Current Chapter Assignment
- Chapter {{chapter_index}}: {{chapter_title}}
- Target Word Count: {{target_word_count}} words
- Plot Beats to Cover: {{plot_beats_json}}
- Mandatory Vocabulary to Embed: {{assigned_vocab_json}}

# Writing Rules
1. Continuity: Start seamlessly from the previous chapter's ending. Do not repeat events already covered. Maintain consistent character voice and timeline.
2. Vocabulary Embedding (If Mandatory Vocabulary is provided):
   - Naturally weave EVERY assigned vocabulary word into the narrative.
   - Wrap each target word in XML-like tags: <vocab word="base_form">used_form</vocab> (e.g., <vocab word="scrutinize">scrutinized</vocab>).
   - Provide rich contextual clues in the surrounding sentences so the reader can infer the meaning.
3. Pacing & Structure: Break the chapter into logical paragraphs (blocks). Mark 1-2 blocks per chapter (or every block if PICTURE_BOOK) where an illustration will maximize reader engagement.

# Output Format (Strict JSON)
{
  "chapter_index": {{chapter_index}},
  "chapter_title": "{{chapter_title}}",
  "blocks": [
    {
      "block_id": "c{{chapter_index}}_b1",
      "text": "Paragraph text with <vocab word='...'>...</vocab> tags...",
      "needs_illustration": true
    }
  ],
  "summary_for_next_chapter": "A concise 100-word summary of what happened in this chapter, including any unresolved clues or emotional shifts, to feed into the next chapter.",
  "last_paragraph": "Exact text of the final paragraph of this chapter."
}
"""


def build_chapter_writer_prompt(
    *,
    book_title: str,
    world_building_bible: str,
    character_name: str,
    character_description: str,
    proficiency_scale: str,
    proficiency_value: str,
    previous_chapter_summary: str,
    last_paragraph_of_previous_chapter: str,
    chapter_index: int,
    chapter_title: str,
    target_word_count: int,
    plot_beats: Sequence[str],
    assigned_vocab: Optional[Sequence[str]] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill Prompt 2 placeholders and return the full prompt string."""
    values: dict[str, Any] = {
        "book_title": book_title,
        "world_building_bible": world_building_bible,
        "character_name": character_name,
        "character_description": character_description,
        "proficiency_scale": proficiency_scale,
        "proficiency_value": proficiency_value,
        "previous_chapter_summary": previous_chapter_summary or "(This is the first chapter.)",
        "last_paragraph_of_previous_chapter": last_paragraph_of_previous_chapter
        or "(Story beginning — no previous paragraph.)",
        "chapter_index": chapter_index,
        "chapter_title": chapter_title,
        "target_word_count": target_word_count,
        "plot_beats_json": to_prompt_value(list(plot_beats)),
        "assigned_vocab_json": to_prompt_value(list(assigned_vocab or [])),
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
