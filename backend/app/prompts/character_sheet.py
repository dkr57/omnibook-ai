"""Prompt 4 — Character Sheet / Art-Direction Prompt Builder."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from app.prompts._fill import fill_template

TEMPLATE = """# Role
You are an expert AI art director specializing in character consistency for publishing.

# Input
- Character Name: {{character_name}}
- User Description: {{character_description}}
- Art Style: {{art_style}}
- Target Audience: {{target_audience}}

# Task
Write a highly detailed image generation prompt to create a "Character Reference Sheet" (turnaround sheet).
- Must show the character from front view, three-quarter view, and side view on a clean, neutral background.
- Lock in exact clothing textures, colors, facial markings, accessories, and proportions.
- Avoid any text or watermarks in the image.

# Output Format (Strict JSON)
{
  "character_sheet_prompt": "Character turnaround reference sheet of {{character_name}}, {{character_description}}, showing front view, 3/4 view, and side profile, consistent outfit and proportions, isolated on a clean off-white paper background, {{art_style}}, masterwork quality, ultra-detailed, no text, no watermark --ar 16:9",
  "negative_prompt": "text, watermark, signature, blurry, deformed hands, extra limbs, inconsistent outfit, multiple different characters, cropped"
}
"""


def build_character_sheet_prompt(
    *,
    character_name: str,
    character_description: str,
    art_style: str,
    target_audience: str,
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill Prompt 4 placeholders and return the full prompt string."""
    values: dict[str, Any] = {
        "character_name": character_name,
        "character_description": character_description,
        "art_style": art_style,
        "target_audience": target_audience,
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
