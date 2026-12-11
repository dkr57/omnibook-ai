"""Auto-seed demo books so Render free-tier restarts keep demo routes alive.

Seeds:
  - ``demo-picture-001`` — PICTURE_BOOK (preschool)
  - ``demo-graded-001`` — GRADED_READER (IELTS / B2)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.agents.router import character_seed_for
from app.models import BookJob, ChapterRecord, JobEvent, utcnow
from app.schemas import JobState

logger = logging.getLogger(__name__)

DEMO_PICTURE_ID = "demo-picture-001"
DEMO_GRADED_ID = "demo-graded-001"

# Minimal valid 1×1 PNG (same bytes as gateway mock base)
_PLACEHOLDER_PNG = bytes(
    [
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
        0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4,
        0x89, 0x00, 0x00, 0x00, 0x0A, 0x49, 0x44, 0x41,
        0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
        0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00,
        0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE,
        0x42, 0x60, 0x82,
    ]
)


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _write_placeholder(path: Path, salt: bytes = b"") -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_PLACEHOLDER_PNG + salt)
    return str(path)


def _picture_payload(books_root: Path) -> dict:
    job_id = DEMO_PICTURE_ID
    img_dir = books_root / job_id / "images"
    anchor = _write_placeholder(img_dir / "character_anchor.png", b"pic-anchor")
    ill1 = _write_placeholder(img_dir / "page-1.png", b"pic-p1")
    ill2 = _write_placeholder(img_dir / "page-2.png", b"pic-p2")
    chapters = [
        {
            "chapter_index": 1,
            "title": "The Soft Night Path",
            "paragraphs": [
                "Luna held her scarf tight. The moon made a silver path through the trees.",
                "She took one brave step. Then another. The night felt friendly now.",
            ],
            "calculated_lexile": 210,
            "cefr_match_rate": 0.96,
            "annotations": [
                {
                    "word": "brave",
                    "phonetic": "/breɪv/",
                    "pos": "adj.",
                    "definition_cn": "勇敢的",
                    "context_sentence": "She took one brave step.",
                    "level_tag": "TARGET",
                }
            ],
            "grammar_notes": [],
            "quizzes": [],
            "parent_prompt": "Ask your child: When did you feel brave today?",
            "status": "APPROVED",
        },
        {
            "chapter_index": 2,
            "title": "A Tiny Star Friend",
            "paragraphs": [
                "A tiny star blinked twice. Luna whispered hello and shared her cream scarf.",
                "Together they followed the soft path until the dark felt like a story.",
            ],
            "calculated_lexile": 225,
            "cefr_match_rate": 0.95,
            "annotations": [
                {
                    "word": "whispered",
                    "phonetic": "/ˈwɪs.pəd/",
                    "pos": "v.",
                    "definition_cn": "低声说",
                    "context_sentence": "Luna whispered hello.",
                    "level_tag": "TARGET",
                }
            ],
            "grammar_notes": [],
            "quizzes": [],
            "parent_prompt": "Ask: What would you share with a new friend at night?",
            "status": "APPROVED",
        },
    ]
    return {
        "config": {
            "job_id": job_id,
            "target_audience": "preschool",
            "render_mode": "PICTURE_BOOK",
            "proficiency_system": "LEXILE",
            "proficiency_value": "220L",
            "learning_goal": "睡前勇气培养",
            "character_profile": (
                "Luna, a soft indigo fox cub with a cream scarf and curious golden eyes"
            ),
            "art_style": "水彩手绘童书风",
            "target_pages": 12,
            "character_seed": character_seed_for(job_id),
        },
        "outline": {
            "book_title": "Luna's Soft Night Path",
            "subtitle": "A courage bedtime story",
            "cover_prompt": "Indigo fox cub under moonlight",
            "character_sheet_prompt": "Cute indigo fox cub, cream scarf",
            "chapters": [
                {
                    "chapter_index": 1,
                    "title": "The Soft Night Path",
                    "page_range": "Page 1-2",
                    "summary": "Luna takes brave steps into the friendly night.",
                    "key_vocabulary": ["brave", "moon", "path"],
                    "visual_scene_brief": "Fox cub on a moonlit forest path",
                },
                {
                    "chapter_index": 2,
                    "title": "A Tiny Star Friend",
                    "page_range": "Page 3-4",
                    "summary": "Luna meets a blinking star and shares her scarf.",
                    "key_vocabulary": ["star", "whisper", "share"],
                    "visual_scene_brief": "Fox cub and tiny star",
                },
            ],
        },
        "chapters": chapters,
        "illustrations": [
            {
                "asset_id": f"{job_id}-ill-1",
                "chapter_index": 1,
                "page_number": 1,
                "prompt_used": "Indigo fox cub on a moonlit forest path, watercolor",
                "image_local_path": ill1,
                "vision_qa_passed": True,
                "vision_qa_feedback": "seed ok",
            },
            {
                "asset_id": f"{job_id}-ill-2",
                "chapter_index": 2,
                "page_number": 2,
                "prompt_used": "Fox cub greeting a tiny blinking star, soft night sky",
                "image_local_path": ill2,
                "vision_qa_passed": True,
                "vision_qa_feedback": "seed ok",
            },
        ],
        "character_anchor_path": anchor,
    }


def _graded_payload(books_root: Path) -> dict:
    job_id = DEMO_GRADED_ID
    img_dir = books_root / job_id / "images"
    anchor = _write_placeholder(img_dir / "character_anchor.png", b"grd-anchor")
    ill1 = _write_placeholder(img_dir / "page-1.png", b"grd-p1")
    ill2 = _write_placeholder(img_dir / "page-2.png", b"grd-p2")
    chapters = [
        {
            "chapter_index": 1,
            "title": "Chapter 1: Salt and Signal",
            "paragraphs": [
                "Along the pier, researchers began to scrutinize the fading tide charts with unusual care.",
                "The archive suggested that coastal storms were no longer ephemeral events but a recurring pattern demanding mitigation.",
            ],
            "calculated_lexile": 1040,
            "cefr_match_rate": 0.88,
            "annotations": [
                {
                    "word": "scrutinize",
                    "phonetic": "/ˈskruː.tɪ.naɪz/",
                    "pos": "v.",
                    "definition_cn": "仔细检查；端详",
                    "context_sentence": "Researchers began to scrutinize the fading tide charts.",
                    "level_tag": "TARGET",
                },
                {
                    "word": "ephemeral",
                    "phonetic": "/ɪˈfem.ər.əl/",
                    "pos": "adj.",
                    "definition_cn": "短暂的；转瞬即逝的",
                    "context_sentence": "Storms were no longer ephemeral events.",
                    "level_tag": "OUT_OF_LEVEL",
                },
            ],
            "grammar_notes": [
                "“no longer … but …” contrasts a discarded assumption with a revised claim."
            ],
            "quizzes": [
                {
                    "question": "What did the archive suggest about coastal storms?",
                    "options": [
                        "They were rare and unpredictable.",
                        "They formed a recurring pattern needing mitigation.",
                        "They had stopped entirely.",
                        "They only affected inland cities.",
                    ],
                    "correct_index": 1,
                    "explanation": "The text states storms were a recurring pattern demanding mitigation.",
                }
            ],
            "parent_prompt": None,
            "status": "APPROVED",
        },
        {
            "chapter_index": 2,
            "title": "Chapter 2: The Quiet Protocol",
            "paragraphs": [
                "By dawn, the lab adopted a quiet protocol: log every anomaly, compare it with prior seasons, and refuse convenient explanations.",
                "The youngest researcher argued that vigilance itself was a form of coastal literacy.",
            ],
            "calculated_lexile": 1080,
            "cefr_match_rate": 0.86,
            "annotations": [
                {
                    "word": "protocol",
                    "phonetic": "/ˈprəʊ.tə.kɒl/",
                    "pos": "n.",
                    "definition_cn": "规程；协议",
                    "context_sentence": "The lab adopted a quiet protocol.",
                    "level_tag": "TARGET",
                },
                {
                    "word": "vigilance",
                    "phonetic": "/ˈvɪdʒ.ɪ.ləns/",
                    "pos": "n.",
                    "definition_cn": "警觉；警惕",
                    "context_sentence": "Vigilance itself was a form of coastal literacy.",
                    "level_tag": "TARGET",
                },
            ],
            "grammar_notes": [
                "Apposition after the colon lists coordinated actions in a protocol."
            ],
            "quizzes": [
                {
                    "question": "What did the quiet protocol require?",
                    "options": [
                        "Ignoring odd readings.",
                        "Logging anomalies and comparing seasons.",
                        "Deleting prior season data.",
                        "Closing the pier permanently.",
                    ],
                    "correct_index": 1,
                    "explanation": "They logged every anomaly and compared it with prior seasons.",
                }
            ],
            "parent_prompt": None,
            "status": "APPROVED",
        },
    ]
    return {
        "config": {
            "job_id": job_id,
            "target_audience": "university_exam",
            "render_mode": "GRADED_READER",
            "proficiency_system": "CEFR",
            "proficiency_value": "B2",
            "learning_goal": "雅思阅读同源训练",
            "character_profile": "A thoughtful young researcher exploring coastal archives",
            "art_style": "极简扁平学术插画",
            "target_pages": 16,
            "character_seed": character_seed_for(job_id),
        },
        "outline": {
            "book_title": "Salt and Signal",
            "subtitle": "A graded coastal reading for CEFR B2",
            "cover_prompt": "Minimal pier at dusk, teal ink wash",
            "character_sheet_prompt": "Young researcher, soft navy coat",
            "chapters": [
                {
                    "chapter_index": 1,
                    "title": "Salt and Signal",
                    "page_range": "Page 1-3",
                    "summary": "Tide charts reveal a recurring storm pattern.",
                    "key_vocabulary": ["scrutinize", "ephemeral", "mitigation"],
                    "visual_scene_brief": "Researchers under a pier lamp",
                },
                {
                    "chapter_index": 2,
                    "title": "The Quiet Protocol",
                    "page_range": "Page 4-6",
                    "summary": "The lab formalizes vigilance as coastal literacy.",
                    "key_vocabulary": ["protocol", "anomaly", "vigilance"],
                    "visual_scene_brief": "Dawn lab with tide logs",
                },
            ],
        },
        "chapters": chapters,
        "illustrations": [
            {
                "asset_id": f"{job_id}-ill-1",
                "chapter_index": 1,
                "page_number": 1,
                "prompt_used": "Minimal pier at dusk, teal ink wash, researchers",
                "image_local_path": ill1,
                "vision_qa_passed": True,
                "vision_qa_feedback": "seed ok",
            },
            {
                "asset_id": f"{job_id}-ill-2",
                "chapter_index": 2,
                "page_number": 3,
                "prompt_used": "Quiet coastal lab at dawn, flat academic illustration",
                "image_local_path": ill2,
                "vision_qa_passed": True,
                "vision_qa_feedback": "seed ok",
            },
        ],
        "character_anchor_path": anchor,
    }


async def _upsert_demo(session: AsyncSession, job_id: str, data: dict) -> None:
    existing = await session.get(BookJob, job_id)
    now = utcnow()
    if existing is None:
        job = BookJob(
            id=job_id,
            state=JobState.INTERACTIVE_PREVIEW_EDIT.value,
            created_at=now,
            updated_at=now,
        )
        session.add(job)
    else:
        job = existing
        job.state = JobState.INTERACTIVE_PREVIEW_EDIT.value
        job.updated_at = now

    job.config_json = _dumps(data["config"])
    job.outline_json = _dumps(data["outline"])
    job.chapters_json = _dumps(data["chapters"])
    job.illustrations_json = _dumps(data["illustrations"])
    job.character_anchor_path = data["character_anchor_path"]

    # Upsert normalized chapter rows (avoid UNIQUE race on delete+insert)
    result = await session.execute(
        select(ChapterRecord).where(ChapterRecord.job_id == job_id)
    )
    by_index = {row.chapter_index: row for row in result.scalars().all()}
    keep_indexes: set[int] = set()
    for ch in data["chapters"]:
        idx = int(ch["chapter_index"])
        keep_indexes.add(idx)
        row = by_index.get(idx)
        if row is None:
            session.add(
                ChapterRecord(
                    job_id=job_id,
                    chapter_index=idx,
                    title=ch["title"],
                    status="APPROVED",
                    content_json=_dumps(ch),
                    created_at=now,
                    updated_at=now,
                )
            )
        else:
            row.title = ch["title"]
            row.status = "APPROVED"
            row.content_json = _dumps(ch)
            row.updated_at = now
    for idx, row in by_index.items():
        if idx not in keep_indexes:
            await session.delete(row)

    # Ensure at least one seed event exists
    with session.no_autoflush:
        ev = await session.execute(
            select(JobEvent).where(
                JobEvent.job_id == job_id,
                JobEvent.event_type == "demo_seeded",
            )
        )
        if ev.scalar_one_or_none() is None:
            session.add(
                JobEvent(
                    job_id=job_id,
                    state=JobState.INTERACTIVE_PREVIEW_EDIT.value,
                    event_type="demo_seeded",
                    message=f"Auto-seeded demo book {job_id}",
                    created_at=now,
                )
            )


async def seed_demo_books(session: AsyncSession) -> None:
    """Idempotently write demo-picture-001 and demo-graded-001 + placeholder images."""
    settings = get_settings()
    books_root = Path(settings.public_books_dir)
    books_root.mkdir(parents=True, exist_ok=True)

    await _upsert_demo(session, DEMO_PICTURE_ID, _picture_payload(books_root))
    await _upsert_demo(session, DEMO_GRADED_ID, _graded_payload(books_root))
    await session.commit()
    logger.info(
        "Demo books seeded: %s, %s → %s",
        DEMO_PICTURE_ID,
        DEMO_GRADED_ID,
        books_root,
    )
