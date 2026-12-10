"""Prompt 5 — Scene-to-Image Director."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from app.prompts._fill import fill_template, mode_for_prompt, to_prompt_value

TEMPLATE = """# Role
You are a storyboard artist and visual director adapting a finalized manuscript into book illustrations.

# Input
- Locked Character Appearance: {{character_description}}
- Locked Art Style: {{art_style}}
- Book Mode: {{mode}}
- Finalized Chapter Text Blocks: {{blocks_needing_illustration_json}}

# Task
For each text block marked `needs_illustration: true`, write a vivid, cinematic image generation prompt that accurately depicts the exact action, emotion, and setting described in that paragraph.

# Rules
1. Visual Fidelity: Every visual detail (props, weather, lighting, character pose) MUST match the finalized text block.
2. Character Consistency: Explicitly describe {{character_name}}'s core visual traits in every prompt where they appear, and design the composition to work seamlessly with the locked Character Reference Sheet.
3. Composition for Layout:
   - If Mode == "PICTURE_BOOK": Leave clean negative space (e.g., soft sky, quiet floor) on one side of the composition so text can be overlaid cleanly without covering the character's face.
   - If Mode == "ACADEMIC_READER": Create editorial, atmospheric spot illustrations or wide chapter headers with rich storytelling detail.

# Output Format (Strict JSON)
{
  "illustrations": [
    {
      "block_id": "c1_b1",
      "visual_description_summary": "Brief Chinese/English note for the user preview UI",
      "image_prompt": "Editorial storybook illustration in {{art_style}}, medium shot of {{character_name}} ({{character_description}}) leaning over an antique mahogany desk in a dimly lit Victorian observatory, holding a magnifying glass over an old glowing celestial map, warm golden lamplight contrasting with deep indigo night outside the arched window, rich textures, clean composition, no text --ar 16:9"
    }
  ]
}
"""


def build_scene_to_image_prompt(
    *,
    character_name: str,
    character_description: str,
    art_style: str,
    mode: str,
    blocks_needing_illustration: Sequence[Mapping[str, Any]],
    extra: Optional[Mapping[str, Any]] = None,
) -> str:
    """Fill Prompt 5 placeholders and return the full prompt string.

    ``blocks_needing_illustration`` should already be the finalized text
    blocks with ``needs_illustration: true`` (text-first gate).
    """
    values: dict[str, Any] = {
        "character_name": character_name,
        "character_description": character_description,
        "art_style": art_style,
        "mode": mode_for_prompt(mode),
        "blocks_needing_illustration_json": to_prompt_value(
            list(blocks_needing_illustration)
        ),
    }
    if extra:
        values.update(extra)
    return fill_template(TEMPLATE, values)
