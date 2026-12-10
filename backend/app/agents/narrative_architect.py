"""Agent 2: Narrative Architect — BookConfig → BookOutline (via Prompt 1)."""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

from app.agents.base import GatewayBackedAgent
from app.prompts import build_outline_planner_prompt
from app.schemas import BookConfig, BookOutline, ChapterOutline


def _split_character(profile: str) -> tuple[str, str]:
    if " - " in profile:
        name, desc = profile.split(" - ", 1)
        return name.strip() or "Hero", desc.strip()
    if "," in profile:
        name, desc = profile.split(",", 1)
        return name.strip() or "Hero", desc.strip()
    parts = profile.strip().split(None, 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return profile.strip() or "Hero", profile.strip() or "a curious protagonist"


class NarrativeArchitectAgent(GatewayBackedAgent):
    """Plan chapter outline + vocab distribution using Prompt 1."""

    async def generate_outline(
        self,
        config: BookConfig,
        *,
        vocab_bank: Optional[Sequence[str]] = None,
        target_total_words: int = 4000,
        character_name: Optional[str] = None,
        character_description: Optional[str] = None,
    ) -> BookOutline:
        name, desc = _split_character(config.character_profile)
        if character_name:
            name = character_name
        if character_description:
            desc = character_description

        prompt = build_outline_planner_prompt(
            mode=config.render_mode,
            target_audience=config.target_audience,
            proficiency_scale=config.proficiency_system,
            proficiency_value=config.proficiency_value,
            learning_goal=config.learning_goal,
            character_name=name,
            character_description=desc,
            target_pages=config.target_pages,
            target_total_words=target_total_words,
            vocab_bank=vocab_bank,
        )
        raw = await self.llm.generate_json(prompt, schema_name="outline")
        return self._to_book_outline(raw, config, name, desc)

    def _to_book_outline(
        self,
        raw: dict[str, Any],
        config: BookConfig,
        character_name: str,
        character_description: str,
    ) -> BookOutline:
        chapters_raw: List[dict[str, Any]] = list(raw.get("chapters") or [])
        chapters: list[ChapterOutline] = []
        for i, ch in enumerate(chapters_raw, start=1):
            idx = int(ch.get("chapter_index") or i)
            beats = ch.get("plot_beats") or []
            summary = "; ".join(beats) if isinstance(beats, list) else str(beats)
            chapters.append(
                ChapterOutline(
                    chapter_index=idx,
                    title=str(ch.get("title") or f"Chapter {idx}"),
                    page_range=str(ch.get("page_range") or f"Page {idx}"),
                    summary=summary or str(ch.get("summary") or ""),
                    key_vocabulary=list(ch.get("assigned_vocab") or ch.get("key_vocabulary") or []),
                    visual_scene_brief=str(
                        ch.get("visual_scene_brief")
                        or (beats[0] if beats else "Scene TBD")
                    ),
                )
            )

        sheet = (
            raw.get("character_sheet_prompt")
            or f"Character turnaround of {character_name}, {character_description}, "
            f"{config.art_style}, no text --ar 16:9"
        )
        return BookOutline(
            book_title=str(raw.get("book_title") or "Untitled OmniBook"),
            subtitle=str(raw.get("subtitle") or ""),
            cover_prompt=str(
                raw.get("cover_prompt")
                or f"Book cover, {raw.get('book_title', 'OmniBook')}, {config.art_style}"
            ),
            character_sheet_prompt=str(sheet),
            chapters=chapters,
        )
