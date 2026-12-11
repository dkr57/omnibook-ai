"""Agent 6: Art Director & Vision QA — character sheet + scene prompts + images.

Text-first: image provider methods must only run after chapter text APPROVED
(and interior art only after the character anchor is locked).
Vision QA compares each page image to the locked anchor; fail → one redraw.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Sequence
from uuid import uuid4

from app.agents.base import GatewayBackedAgent
from app.agents.narrative_architect import _split_character
from app.agents.router import character_seed_for
from app.config import get_settings
from app.prompts import build_character_sheet_prompt, build_scene_to_image_prompt
from app.schemas import BookConfig, ChapterContent, IllustrationAsset


class ArtDirectorAgent(GatewayBackedAgent):
    """Generate character-sheet prompts/images and per-block illustration assets."""

    def _seed(self, config: BookConfig, job_id: str) -> int:
        if config.character_seed is not None:
            return int(config.character_seed)
        return character_seed_for(job_id)

    def _character_lock(self, config: BookConfig) -> str:
        name, desc = _split_character(config.character_profile)
        return f"{name}: {desc}. Art style: {config.art_style}"

    async def build_character_sheet_prompts(
        self, config: BookConfig
    ) -> dict[str, str]:
        name, desc = _split_character(config.character_profile)
        prompt = build_character_sheet_prompt(
            character_name=name,
            character_description=desc,
            art_style=config.art_style,
            target_audience=config.target_audience,
        )
        raw = await self.llm.generate_json(prompt, schema_name="character")
        return {
            "character_sheet_prompt": str(raw.get("character_sheet_prompt") or ""),
            "negative_prompt": str(raw.get("negative_prompt") or ""),
        }

    async def generate_character_anchor(
        self,
        config: BookConfig,
        *,
        job_id: str,
        output_dir: Optional[str] = None,
        text_approved: bool = False,
    ) -> str:
        """Write character reference sheet image; return local path.

        ``text_approved`` must be True (all chapters APPROVED) before calling.
        """
        if not text_approved:
            raise RuntimeError(
                "ArtDirector: character anchor generation blocked — "
                "text-first invariant requires all chapters APPROVED first."
            )
        prompts = await self.build_character_sheet_prompts(config)
        settings = get_settings()
        base = Path(output_dir or settings.public_books_dir) / job_id / "images"
        out = base / "character_anchor.png"
        return await self.image.generate_to_path(
            prompts["character_sheet_prompt"],
            out,
            negative_prompt=prompts.get("negative_prompt", ""),
            redraw_salt=f"anchor-{uuid4().hex[:8]}",
            character_seed=self._seed(config, job_id),
            character_lock=self._character_lock(config),
        )

    async def build_scene_prompts(
        self,
        config: BookConfig,
        blocks_needing_illustration: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        name, desc = _split_character(config.character_profile)
        prompt = build_scene_to_image_prompt(
            character_name=name,
            character_description=desc,
            art_style=config.art_style,
            mode=config.render_mode,
            blocks_needing_illustration=blocks_needing_illustration,
        )
        return await self.llm.generate_json(prompt, schema_name="scene")

    def _blocks_for_chapters(
        self, config: BookConfig, chapters: Sequence[ChapterContent]
    ) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
        for ch in chapters:
            for i, para in enumerate(ch.paragraphs, start=1):
                # PICTURE_BOOK: every block; graded: first paragraph as header art
                needs = config.render_mode == "PICTURE_BOOK" or i == 1
                if needs:
                    # Picture book: chapter_index == page beat; graded: chapter page.
                    page_number = ch.chapter_index
                    blocks.append(
                        {
                            "block_id": f"c{ch.chapter_index}_b{i}",
                            "chapter_index": ch.chapter_index,
                            "page_number": page_number,
                            "text": para,
                            "needs_illustration": True,
                        }
                    )
        return blocks

    async def _generate_with_vision_qa(
        self,
        *,
        image_prompt: str,
        output_path: Path,
        reference_image_path: str,
        redraw_salt: str = "",
        character_seed: int = 42,
        character_lock: str = "",
    ) -> tuple[str, bool, str]:
        """Generate image, Vision-QA vs anchor; on fail redraw once (SPEC §4)."""
        # Prepend locked appearance so free Pollinations stays on-character.
        locked_prompt = (
            f"{character_lock}. {image_prompt}" if character_lock else image_prompt
        )
        path = await self.image.generate_to_path(
            locked_prompt,
            output_path,
            reference_image_path=reference_image_path,
            redraw_salt=redraw_salt or uuid4().hex[:8],
            character_seed=character_seed,
            character_lock=character_lock,
        )
        qa = await self.vision.critique(
            reference_image_path=reference_image_path,
            candidate_image_path=path,
            scene_prompt=locked_prompt,
        )
        if qa.passed:
            return path, True, qa.feedback

        # One automatic redraw only (same seed → consistent silhouette)
        path = await self.image.generate_to_path(
            locked_prompt,
            output_path,
            reference_image_path=reference_image_path,
            redraw_salt=f"redraw-{uuid4().hex[:8]}",
            character_seed=character_seed,
            character_lock=character_lock,
        )
        qa2 = await self.vision.critique(
            reference_image_path=reference_image_path,
            candidate_image_path=path,
            scene_prompt=locked_prompt,
        )
        feedback = (
            f"First pass failed ({qa.feedback}); redraw → {qa2.feedback}"
        )
        return path, qa2.passed, feedback

    async def generate_illustrations(
        self,
        config: BookConfig,
        chapters: Sequence[ChapterContent],
        *,
        job_id: str,
        reference_image_path: str,
        output_dir: Optional[str] = None,
        text_approved: bool = False,
        anchor_locked: bool = False,
    ) -> list[IllustrationAsset]:
        """Batch interior illustrations with reference-image anchor + Vision QA.

        Requires text APPROVED + locked character anchor (SPEC text-first).
        """
        if not text_approved:
            raise RuntimeError(
                "ArtDirector: illustrations blocked — chapters must be APPROVED."
            )
        if not anchor_locked:
            raise RuntimeError(
                "ArtDirector: illustrations blocked — character anchor must be locked."
            )
        if not reference_image_path or not Path(reference_image_path).is_file():
            raise RuntimeError(
                "ArtDirector: illustrations blocked — locked reference image missing."
            )

        blocks = self._blocks_for_chapters(config, chapters)
        scene = await self.build_scene_prompts(config, blocks)
        settings = get_settings()
        base = Path(output_dir or settings.public_books_dir) / job_id / "images"

        by_id: dict[str, dict[str, Any]] = {
            str(item.get("block_id")): item
            for item in (scene.get("illustrations") or [])
            if item.get("block_id")
        }
        # Ensure every requested block gets an asset (Mock fixtures may omit some).
        for block in blocks:
            bid = str(block["block_id"])
            if bid not in by_id:
                by_id[bid] = {
                    "block_id": bid,
                    "image_prompt": (
                        f"Storybook illustration for {bid}: {block.get('text', '')[:160]}, "
                        f"{config.art_style}, consistent character, no text --ar 16:9"
                    ),
                }

        seed = self._seed(config, job_id)
        lock = self._character_lock(config)
        assets: list[IllustrationAsset] = []
        for block in blocks:
            block_id = str(block["block_id"])
            item = by_id[block_id]
            image_prompt = str(item.get("image_prompt") or "")
            out = base / f"{block_id}.png"
            path, passed, feedback = await self._generate_with_vision_qa(
                image_prompt=image_prompt,
                output_path=out,
                reference_image_path=reference_image_path,
                redraw_salt=block_id,
                character_seed=seed,
                character_lock=lock,
            )
            chapter_index = int(block.get("chapter_index") or 1)
            page_number = int(block.get("page_number") or chapter_index)
            assets.append(
                IllustrationAsset(
                    asset_id=block_id,
                    chapter_index=chapter_index,
                    page_number=page_number,
                    prompt_used=image_prompt,
                    image_local_path=path,
                    vision_qa_passed=passed,
                    vision_qa_feedback=feedback,
                )
            )
        return assets

    async def redraw_single_illustration(
        self,
        config: BookConfig,
        *,
        job_id: str,
        asset: IllustrationAsset,
        reference_image_path: str,
        prompt_override: Optional[str] = None,
        output_dir: Optional[str] = None,
        text_approved: bool = False,
        anchor_locked: bool = False,
    ) -> IllustrationAsset:
        """Partial redraw of one page — must not touch sibling assets / anchor."""
        if not text_approved:
            raise RuntimeError(
                "ArtDirector: redraw blocked — chapters must be APPROVED."
            )
        if not anchor_locked:
            raise RuntimeError(
                "ArtDirector: redraw blocked — character anchor must be locked."
            )
        if not reference_image_path or not Path(reference_image_path).is_file():
            raise RuntimeError(
                "ArtDirector: redraw blocked — locked reference image missing."
            )

        settings = get_settings()
        base = Path(output_dir or settings.public_books_dir) / job_id / "images"
        out = base / f"{asset.asset_id}.png"
        image_prompt = (prompt_override or asset.prompt_used or "").strip()
        if not image_prompt:
            name, desc = _split_character(config.character_profile)
            image_prompt = (
                f"Editorial storybook illustration in {config.art_style}, "
                f"{name} ({desc}), page {asset.page_number}, "
                "consistent character, clean composition, no text --ar 16:9"
            )

        path, passed, feedback = await self._generate_with_vision_qa(
            image_prompt=image_prompt,
            output_path=out,
            reference_image_path=reference_image_path,
            redraw_salt=f"partial-{asset.asset_id}-{uuid4().hex[:8]}",
            character_seed=self._seed(config, job_id),
            character_lock=self._character_lock(config),
        )
        return IllustrationAsset(
            asset_id=asset.asset_id,
            chapter_index=asset.chapter_index,
            page_number=asset.page_number,
            prompt_used=image_prompt,
            image_local_path=path,
            vision_qa_passed=passed,
            vision_qa_feedback=feedback,
        )
