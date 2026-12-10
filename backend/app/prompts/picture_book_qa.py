"""PICTURE_BOOK parent Q&A companion (Agent 5 non-academic path).

SPEC §3 ``ChapterContent.parent_prompt`` and §4 Agent 5: when mode is
PICTURE_BOOK, generate a short warm parent–child interaction prompt instead
of academic exercises.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from app.prompts._fill import fill_template

TEMPLATE = """# Role
You are a warm early-childhood literacy coach designing parent–child read-aloud prompts.

# Input
- Target Audience: {{target_audience}}
- Proficiency Level: {{proficiency_scale}} {{proficiency_value}}
- Learning Goal: {{learning_goal}}
- Character: {{character_name}} ({{character_description}})
- Page / Chapter Title: {{chapter_title}}
- Page Text: {{chapter_full_text}}

# Task
Based strictly on the provided page text, write ONE short parent–child interaction prompt (1–2 sentences) that:
1. Invites the caregiver to ask an open, age-appropriate question after reading.
2. Connects to the character's feelings, a simple plot detail, or a real-life parallel.
3. Stays warm, concrete, and free of exam-style jargon.

# Output Format (Strict JSON)
{
  "parent_prompt": "After reading, ask your child: Why do you think {{character_name}} felt brave? Have you ever felt the same way?",
  "follow_up_hint": "Optional gentle tip for the caregiver (one short sentence)."
}
"""


def build_picture_book_qa_prompt(
    *,
    target_audience: str,
    proficiency_scale: str,
    proficiency_value: str,
    learning_goal: str,
    character_name: str,
    character_description: str,
    chapter_title: str,
    chapter_full_text: str,
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill the PICTURE_BOOK companion prompt and return the full string."""
    values: dict[str, Any] = {
        "target_audience": target_audience,
        "proficiency_scale": proficiency_scale,
        "proficiency_value": proficiency_value,
        "learning_goal": learning_goal,
        "character_name": character_name,
        "character_description": character_description,
        "chapter_title": chapter_title,
        "chapter_full_text": chapter_full_text,
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
