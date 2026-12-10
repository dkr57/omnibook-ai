"""Prompt 1 — Outline & Vocab Planner."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from app.prompts._fill import fill_template, mode_for_prompt, to_prompt_value

TEMPLATE = """# Role
You are an elite curriculum designer, children's book editor, and EFL (English as a Foreign Language) publishing director.

# Input Context
- Mode: {{mode}} ("PICTURE_BOOK" or "ACADEMIC_READER")
- Target Audience: {{target_audience}}
- Proficiency Level: {{proficiency_scale}} {{proficiency_value}}
- Learning Goal: {{learning_goal}}
- Main Character: {{character_name}} - {{character_description}}
- Target Pages: {{target_pages}}
- Target Total Words: {{target_total_words}}
- Mandatory Vocabulary Bank (if ACADEMIC_READER): {{vocab_bank_json}}

# Task
Design a cohesive, engaging, and logically tight book outline.
1. If Mode == "PICTURE_BOOK":
   - Divide the story into {{target_pages}} sequential page-beats (total words ~500).
   - Ensure a clear beginning, rising action, climax, and heartwarming resolution suitable for young readers.
   - Each beat must have a distinct visual action.
2. If Mode == "ACADEMIC_READER":
   - Divide the story into 5 cohesive chapters (total words ~{{target_total_words}}).
   - Distribute the Mandatory Vocabulary Bank evenly across the 5 chapters (8-10 words per chapter) so that the words fit naturally into the plot context.
   - Ensure the plot has intellectual depth, suspense, or real-world academic themes suitable for {{target_audience}}.

# Output Format (Strict JSON)
{
  "book_title": "string",
  "subtitle": "string",
  "world_building_bible": "A 3-sentence summary of the setting, tone, and rules of the story world to maintain consistency.",
  "chapters": [
    {
      "chapter_index": 1,
      "title": "string",
      "target_word_count": 800,
      "plot_beats": ["Beat 1...", "Beat 2...", "Beat 3..."],
      "assigned_vocab": ["word1", "word2"]
    }
  ]
}
"""


def build_outline_planner_prompt(
    *,
    mode: str,
    target_audience: str,
    proficiency_scale: str,
    proficiency_value: str,
    learning_goal: str,
    character_name: str,
    character_description: str,
    target_pages: int,
    target_total_words: int | str = 4000,
    vocab_bank: Optional[Sequence[str]] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill Prompt 1 placeholders and return the full prompt string."""
    values: dict[str, Any] = {
        "mode": mode_for_prompt(mode),
        "target_audience": target_audience,
        "proficiency_scale": proficiency_scale,
        "proficiency_value": proficiency_value,
        "learning_goal": learning_goal,
        "character_name": character_name,
        "character_description": character_description,
        "target_pages": target_pages,
        "target_total_words": target_total_words,
        "vocab_bank_json": to_prompt_value(list(vocab_bank or [])),
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
