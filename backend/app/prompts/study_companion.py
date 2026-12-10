"""Prompt 3 — Academic Study Companion & Exercise Generator."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from app.prompts._fill import fill_template, to_prompt_value

TEMPLATE = """# Role
You are a senior IELTS / TOEFL test developer and academic English tutor.

# Input
- Target Level: {{proficiency_scale}} {{proficiency_value}}
- Chapter Text: {{chapter_full_text}}
- Embedded Vocabulary List: {{assigned_vocab_json}}

# Task
Based strictly on the provided Chapter Text, generate high-value study materials for the sidebar and end-of-chapter review:
1. Vocabulary Cards: For every word in the Embedded Vocabulary List, extract its exact contextual meaning as used in this chapter, IPA phonetic transcription, part of speech, English definition, and Chinese translation.
2. Complex Sentence Breakdown: Pick 1-2 syntactically rich sentences from the chapter and break down their grammar structure (clauses, modifiers) clearly.
3. Reading Comprehension Exercises: Create 3 exam-style questions (1 True/False/Not Given, 1 Multiple Choice for inference, 1 Sentence Completion) with answers and detailed explanations referencing the text.

# Output Format (Strict JSON)
{
  "vocab_cards": [
    {
      "word": "scrutinize",
      "phonetic": "/ˈskruː.tɪ.naɪz/",
      "pos": "v.",
      "en_definition": "to examine something very carefully",
      "zh_meaning": "仔细检查，端详"
    }
  ],
  "grammar_spotlight": [
    {
      "sentence": "Exact sentence from text...",
      "analysis": "Clear breakdown of main clause, subordinate clause, and rhetorical function."
    }
  ],
  "exercises": [
    {
      "question_type": "TRUE_FALSE_NOT_GIVEN",
      "question": "string",
      "options": ["TRUE", "FALSE", "NOT GIVEN"],
      "correct_answer": "FALSE",
      "explanation": "string"
    }
  ]
}
"""


def build_study_companion_prompt(
    *,
    proficiency_scale: str,
    proficiency_value: str,
    chapter_full_text: str,
    assigned_vocab: Optional[Sequence[str]] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill Prompt 3 placeholders and return the full prompt string."""
    values: dict[str, Any] = {
        "proficiency_scale": proficiency_scale,
        "proficiency_value": proficiency_value,
        "chapter_full_text": chapter_full_text,
        "assigned_vocab_json": to_prompt_value(list(assigned_vocab or [])),
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
