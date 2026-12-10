"""Valid-shaped JSON fixtures for MockLLMProvider (offline tests)."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any


OUTLINE_FIXTURE: dict[str, Any] = {
    "book_title": "Luna and the Midnight Map",
    "subtitle": "A graded adventure of courage and curiosity",
    "world_building_bible": (
        "A gentle Victorian observatory town where stars whisper clues. "
        "Tone is warm suspense with academic curiosity. "
        "Magic exists only as metaphor for scientific discovery."
    ),
    "chapters": [
        {
            "chapter_index": 1,
            "title": "The Dusty Atlas",
            "target_word_count": 800,
            "plot_beats": [
                "Luna finds a glowing celestial map in the attic.",
                "She notices a missing constellation.",
                "A soft knock at the observatory door.",
            ],
            "assigned_vocab": ["scrutinize", "hypothesis", "orb"],
        },
        {
            "chapter_index": 2,
            "title": "Signals in the Fog",
            "target_word_count": 800,
            "plot_beats": [
                "Luna follows faint lantern signals.",
                "She meets a rival apprentice.",
                "They agree to compare star charts at dawn.",
            ],
            "assigned_vocab": ["persist", "evidence", "navigate"],
        },
    ],
}


PICTURE_BOOK_OUTLINE_FIXTURE: dict[str, Any] = {
    "book_title": "Space Bear Finds Courage",
    "subtitle": "A gentle bedtime adventure",
    "world_building_bible": (
        "A soft toy space bear travels among friendly stars. "
        "Tone is calm and brave. Night feels safe."
    ),
    "chapters": [],  # filled dynamically by target_pages
}


# Graded-reader chapter prose kept within B2 Lexile gate (±150L of ~950L)
# while still exposing TARGET vocab tags for pedagogy / highlight UI.
CHAPTER_FIXTURE: dict[str, Any] = {
    "chapter_index": 1,
    "chapter_title": "The Dusty Atlas",
    "blocks": [
        {
            "block_id": "c1_b1",
            "text": (
                "The girl went up to the old room. She looked at a map on the desk. "
                "A soft light came from the page. She began to "
                "<vocab word='scrutinize'>scrutinize</vocab> every mark with care."
            ),
            "needs_illustration": True,
        },
        {
            "block_id": "c1_b2",
            "text": (
                "She formed a clear <vocab word='hypothesis'>hypothesis</vocab>: "
                "the missing stars were a coded invitation, not a simple error. "
                "Then she heard a soft knock at the door."
            ),
            "needs_illustration": False,
        },
    ],
    "summary_for_next_chapter": (
        "The girl finds a glowing map, forms a hypothesis about missing stars, "
        "and hears a knock at the door."
    ),
    "last_paragraph": (
        "She formed a clear hypothesis: the missing stars were a coded invitation, "
        "not a simple error. Then she heard a soft knock at the door."
    ),
}


# Ultra-simple page beat (≤60 words) that passes Lexile≈250L ±150 via NLP gate.
# Picture-book routing maps each outline chapter_index → one page beat.
PICTURE_BOOK_CHAPTER_FIXTURE: dict[str, Any] = {
    "chapter_index": 1,
    "chapter_title": "A Soft Knock",
    "blocks": [
        {
            "block_id": "c1_b1",
            "text": (
                "I see the night. The light is soft. "
                "I feel happy and brave."
            ),
            "needs_illustration": True,
        },
    ],
    "summary_for_next_chapter": "The child feels brave under soft night light.",
    "last_paragraph": "I feel happy and brave.",
}


PEDAGOGY_FIXTURE: dict[str, Any] = {
    "vocab_cards": [
        {
            "word": "scrutinize",
            "phonetic": "/ˈskruː.tɪ.naɪz/",
            "pos": "v.",
            "en_definition": "to examine something very carefully",
            "zh_meaning": "仔细检查，端详",
        },
        {
            "word": "hypothesis",
            "phonetic": "/haɪˈpɒθ.ə.sɪs/",
            "pos": "n.",
            "en_definition": "an idea that can be tested",
            "zh_meaning": "假设",
        },
    ],
    "grammar_spotlight": [
        {
            "sentence": (
                "She formed a careful hypothesis: the missing constellation "
                "was a coded invitation, not a printing error."
            ),
            "analysis": (
                "Main clause + colon appositive explanation; contrast via "
                "'not a printing error'."
            ),
        }
    ],
    "exercises": [
        {
            "question_type": "TRUE_FALSE_NOT_GIVEN",
            "question": "Luna found the atlas in the kitchen.",
            "options": ["TRUE", "FALSE", "NOT GIVEN"],
            "correct_answer": "FALSE",
            "explanation": "The text says she climbed into the attic.",
        },
        {
            "question_type": "MULTIPLE_CHOICE",
            "question": "What does Luna believe the missing constellation is?",
            "options": [
                "A printing error",
                "A coded invitation",
                "A weather symbol",
                "A school assignment",
            ],
            "correct_answer": "A coded invitation",
            "explanation": "Her hypothesis treats it as a coded invitation.",
        },
        {
            "question_type": "SENTENCE_COMPLETION",
            "question": "Luna began to ________ the faded atlas.",
            "options": ["scrutinize"],
            "correct_answer": "scrutinize",
            "explanation": "Directly from the first paragraph.",
        },
    ],
}


PICTURE_BOOK_QA_FIXTURE: dict[str, Any] = {
    "parent_prompt": (
        "After reading, ask your child: Why do you think Luna felt curious "
        "about the glowing map? Have you ever discovered something surprising?"
    ),
    "follow_up_hint": "Let your child point to the picture while answering.",
}


CHARACTER_SHEET_FIXTURE: dict[str, Any] = {
    "character_sheet_prompt": (
        "Character turnaround reference sheet of Luna, a curious girl with "
        "chestnut braids, navy coat, and brass pocket watch, showing front view, "
        "3/4 view, and side profile, consistent outfit and proportions, isolated "
        "on a clean off-white paper background, watercolor storybook style, "
        "masterwork quality, ultra-detailed, no text, no watermark --ar 16:9"
    ),
    "negative_prompt": (
        "text, watermark, signature, blurry, deformed hands, extra limbs, "
        "inconsistent outfit, multiple different characters, cropped"
    ),
}


SCENE_FIXTURE: dict[str, Any] = {
    "illustrations": [
        {
            "block_id": "c1_b1",
            "visual_description_summary": "Luna scrutinizes a glowing atlas in the attic.",
            "image_prompt": (
                "Editorial storybook illustration in watercolor storybook style, "
                "medium shot of Luna (curious girl with chestnut braids, navy coat) "
                "leaning over an antique mahogany desk in a dusty attic, holding a "
                "faded atlas with a soft gold orb of light, warm lamplight, clean "
                "composition, no text --ar 16:9"
            ),
        }
    ]
}


ROUTER_FIXTURE: dict[str, Any] = {
    "render_mode": "GRADED_READER",
    "proficiency_system": "CEFR",
    "proficiency_value": "B2",
    "suggested_lexile_range": "950L-1150L",
    "suggested_words_per_chapter": 800,
}


_KIND_MAP: dict[str, dict[str, Any]] = {
    "outline": OUTLINE_FIXTURE,
    "chapter": CHAPTER_FIXTURE,
    "pedagogy": PEDAGOGY_FIXTURE,
    "study_companion": PEDAGOGY_FIXTURE,
    "picture_book_qa": PICTURE_BOOK_QA_FIXTURE,
    "parent_qa": PICTURE_BOOK_QA_FIXTURE,
    "character": CHARACTER_SHEET_FIXTURE,
    "character_sheet": CHARACTER_SHEET_FIXTURE,
    "scene": SCENE_FIXTURE,
    "scene_to_image": SCENE_FIXTURE,
    "router": ROUTER_FIXTURE,
}


_TARGET_PAGES_RE = re.compile(r"Target Pages:\s*(\d+)", re.IGNORECASE)
_MODE_RE = re.compile(
    r'Mode:\s*"?(PICTURE_BOOK|GRADED_READER|ACADEMIC_READER)"?', re.IGNORECASE
)
_BLOCK_ID_RE = re.compile(r'"block_id"\s*:\s*"([^"]+)"')


def _picture_book_outline(pages: int) -> dict[str, Any]:
    payload = deepcopy(PICTURE_BOOK_OUTLINE_FIXTURE)
    beats = [
        "Little Bear looks at the soft night sky.",
        "A friendly star blinks hello.",
        "Little Bear takes one brave step.",
        "He finds a warm path of light.",
        "A small worry comes, then goes.",
        "Friends cheer for his brave heart.",
        "He shares the star light.",
        "Everyone rests under the moon.",
    ]
    chapters = []
    for i in range(1, max(pages, 1) + 1):
        beat = beats[(i - 1) % len(beats)]
        chapters.append(
            {
                "chapter_index": i,
                "title": f"Page {i}",
                "page_range": f"Page {i}",
                "target_word_count": 40,
                "plot_beats": [beat],
                "assigned_vocab": ["brave", "soft", "star"][:2],
                "visual_scene_brief": beat,
            }
        )
    payload["chapters"] = chapters
    return payload


def _graded_outline(pages: int) -> dict[str, Any]:
    payload = deepcopy(OUTLINE_FIXTURE)
    # Academic prompt uses ~5 chapters; honor target_pages when larger.
    n = max(2, min(pages, 8))
    base = list(payload["chapters"])
    chapters = []
    for i in range(1, n + 1):
        src = deepcopy(base[(i - 1) % len(base)])
        src["chapter_index"] = i
        src["title"] = src.get("title", f"Chapter {i}") + (f" ({i})" if i > 2 else "")
        if i > 2:
            src["title"] = f"Chapter {i}: Continuing the Map"
            src["plot_beats"] = [
                f"Beat A for chapter {i}.",
                f"Beat B for chapter {i}.",
                f"Beat C for chapter {i}.",
            ]
            src["assigned_vocab"] = ["persist", "evidence", "navigate"]
        chapters.append(src)
    payload["chapters"] = chapters
    return payload


def fixture_for(
    schema_name: str | None,
    *,
    prompt: str = "",
    **kwargs: Any,
) -> dict[str, Any]:
    """Return a deep copy of the fixture for ``schema_name`` (default: outline)."""
    key = (schema_name or "outline").strip().lower()
    prompt = prompt or ""

    if key == "outline":
        mode_match = _MODE_RE.search(prompt)
        mode = (mode_match.group(1).upper() if mode_match else "GRADED_READER")
        if mode == "ACADEMIC_READER":
            mode = "GRADED_READER"
        pages_match = _TARGET_PAGES_RE.search(prompt)
        pages = int(pages_match.group(1)) if pages_match else int(kwargs.get("target_pages") or 8)
        if mode == "PICTURE_BOOK":
            return _picture_book_outline(pages)
        return _graded_outline(pages)

    if key == "chapter":
        mode = str(kwargs.get("render_mode") or "").upper()
        if not mode and "PICTURE_BOOK" in prompt.upper():
            mode = "PICTURE_BOOK"
        if mode == "PICTURE_BOOK" or "target_word_count: 50" in prompt.lower() or "target_word_count: 40" in prompt.lower():
            payload = deepcopy(PICTURE_BOOK_CHAPTER_FIXTURE)
        else:
            payload = deepcopy(CHAPTER_FIXTURE)
        if "chapter_index" in kwargs:
            idx = kwargs["chapter_index"]
            payload["chapter_index"] = idx
            for bi, block in enumerate(payload["blocks"], start=1):
                block["block_id"] = f"c{idx}_b{bi}"
        if kwargs.get("chapter_title"):
            payload["chapter_title"] = kwargs["chapter_title"]
        return payload

    if key in {"scene", "scene_to_image"}:
        block_ids = _BLOCK_ID_RE.findall(prompt)
        if kwargs.get("block_ids"):
            block_ids = list(kwargs["block_ids"])
        if not block_ids:
            return deepcopy(SCENE_FIXTURE)
        illustrations = []
        for bid in block_ids:
            illustrations.append(
                {
                    "block_id": bid,
                    "visual_description_summary": f"Scene for {bid}",
                    "image_prompt": (
                        f"Editorial storybook illustration for block {bid}, "
                        "consistent character, clean composition, no text --ar 16:9"
                    ),
                }
            )
        return {"illustrations": illustrations}

    if key == "router":
        payload = deepcopy(ROUTER_FIXTURE)
        if "PICTURE_BOOK" in prompt.upper() or "preschool" in prompt.lower():
            payload["render_mode"] = "PICTURE_BOOK"
            payload["suggested_words_per_chapter"] = 50
        return payload

    if key not in _KIND_MAP:
        return deepcopy(OUTLINE_FIXTURE)
    return deepcopy(_KIND_MAP[key])
