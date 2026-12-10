"""Prompt template builders for OmniBook Agents 2–6.

All five prompts from ``全链prompt.md`` plus the PICTURE_BOOK parent Q&A
companion. Builders fill ``{{placeholders}}`` and return full prompt strings
with output-format instructions intact.
"""

from app.prompts.chapter_writer import build_chapter_writer_prompt
from app.prompts.character_sheet import build_character_sheet_prompt
from app.prompts.outline_planner import build_outline_planner_prompt
from app.prompts.picture_book_qa import build_picture_book_qa_prompt
from app.prompts.scene_to_image import build_scene_to_image_prompt
from app.prompts.study_companion import build_study_companion_prompt

__all__ = [
    "build_outline_planner_prompt",
    "build_chapter_writer_prompt",
    "build_study_companion_prompt",
    "build_picture_book_qa_prompt",
    "build_character_sheet_prompt",
    "build_scene_to_image_prompt",
]
