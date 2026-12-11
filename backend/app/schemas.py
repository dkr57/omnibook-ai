"""Pydantic v2 core data contracts — SPEC v2.0 §3.

Canonical naming follows `产品与系统规格.md`. Aliases from `阅读书本生成器.md`
(`ACADEMIC_READER`, alternate audience labels) are normalized on ingest.
"""

from enum import Enum
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Pipeline state machine (SPEC §4) — STATE_1 .. STATE_9
# ---------------------------------------------------------------------------

class JobState(str, Enum):
    """Persisted book-job states. Order is text-first then illustration."""

    ONBOARDING_QA = "ONBOARDING_Q&A"  # STATE_1
    OUTLINE_GENERATION = "OUTLINE_GENERATION"  # STATE_2
    AWAITING_OUTLINE_CONFIRM = "AWAITING_OUTLINE_CONFIRM"  # STATE_3
    TEXT_GENERATION_LOOP = "TEXT_GENERATION_LOOP"  # STATE_4
    CHARACTER_ANCHOR_GEN = "CHARACTER_ANCHOR_GEN"  # STATE_5
    AWAITING_ANCHOR_CONFIRM = "AWAITING_ANCHOR_CONFIRM"  # STATE_6
    ILLUSTRATION_BATCH_GEN = "ILLUSTRATION_BATCH_GEN"  # STATE_7
    INTERACTIVE_PREVIEW_EDIT = "INTERACTIVE_PREVIEW_EDIT"  # STATE_8
    PDF_COMPILATION = "PDF_COMPILATION"  # STATE_9


PIPELINE_ORDER: list[JobState] = [
    JobState.ONBOARDING_QA,
    JobState.OUTLINE_GENERATION,
    JobState.AWAITING_OUTLINE_CONFIRM,
    JobState.TEXT_GENERATION_LOOP,
    JobState.CHARACTER_ANCHOR_GEN,
    JobState.AWAITING_ANCHOR_CONFIRM,
    JobState.ILLUSTRATION_BATCH_GEN,
    JobState.INTERACTIVE_PREVIEW_EDIT,
    JobState.PDF_COMPILATION,
]

# Explicit STATE_N aliases for docs / tests
STATE_1 = JobState.ONBOARDING_QA
STATE_2 = JobState.OUTLINE_GENERATION
STATE_3 = JobState.AWAITING_OUTLINE_CONFIRM
STATE_4 = JobState.TEXT_GENERATION_LOOP
STATE_5 = JobState.CHARACTER_ANCHOR_GEN
STATE_6 = JobState.AWAITING_ANCHOR_CONFIRM
STATE_7 = JobState.ILLUSTRATION_BATCH_GEN
STATE_8 = JobState.INTERACTIVE_PREVIEW_EDIT
STATE_9 = JobState.PDF_COMPILATION

RenderMode = Literal["PICTURE_BOOK", "GRADED_READER"]
# Secondary SPEC uses ACADEMIC_READER for the graded path
RENDER_MODE_ALIASES: dict[str, RenderMode] = {
    "PICTURE_BOOK": "PICTURE_BOOK",
    "GRADED_READER": "GRADED_READER",
    "ACADEMIC_READER": "GRADED_READER",
}

AUDIENCE_ALIASES: dict[str, str] = {
    "preschool": "preschool",
    "primary": "primary",
    "elementary": "primary",
    "high_school": "high_school",
    "middle_school": "high_school",
    "university_exam": "university_exam",
    "ielts_prep": "university_exam",
}


def normalize_render_mode(value: str) -> RenderMode:
    """Map ACADEMIC_READER → GRADED_READER; pass through canonical modes."""
    key = (value or "").strip().upper()
    if key not in RENDER_MODE_ALIASES:
        raise ValueError(
            f"Unknown render_mode {value!r}; expected PICTURE_BOOK | "
            "GRADED_READER | ACADEMIC_READER"
        )
    return RENDER_MODE_ALIASES[key]


def normalize_audience(value: str) -> str:
    key = (value or "").strip().lower()
    if key not in AUDIENCE_ALIASES:
        raise ValueError(f"Unknown target_audience {value!r}")
    return AUDIENCE_ALIASES[key]


# ---------------------------------------------------------------------------
# SPEC §3 core schemas
# ---------------------------------------------------------------------------

class BookConfig(BaseModel):
    job_id: str
    target_audience: Literal["preschool", "primary", "high_school", "university_exam"]
    render_mode: Literal["PICTURE_BOOK", "GRADED_READER"]  # Router Agent 判定
    proficiency_system: Literal["CEFR", "LEXILE"]
    proficiency_value: str  # e.g. "B2" or "850L"
    learning_goal: str
    character_profile: str
    art_style: str
    target_pages: int = Field(default=8, ge=4, le=40)
    # Stable Pollinations seed for cross-page character consistency (zero-cost path)
    character_seed: Optional[int] = None

    @field_validator("render_mode", mode="before")
    @classmethod
    def _coerce_render_mode(cls, v: Any) -> str:
        return normalize_render_mode(str(v))

    @field_validator("target_audience", mode="before")
    @classmethod
    def _coerce_audience(cls, v: Any) -> str:
        return normalize_audience(str(v))


class ChapterOutline(BaseModel):
    chapter_index: int
    title: str
    page_range: str
    summary: str
    key_vocabulary: List[str]
    visual_scene_brief: str


class BookOutline(BaseModel):
    book_title: str
    subtitle: str
    cover_prompt: str
    character_sheet_prompt: str
    chapters: List[ChapterOutline]


class WordAnnotation(BaseModel):
    word: str
    phonetic: str
    pos: str
    definition_cn: str
    context_sentence: str
    level_tag: Literal["TARGET", "OUT_OF_LEVEL"]


class QuizQuestion(BaseModel):
    question: str
    options: List[str]
    correct_index: int
    explanation: str


class ChapterContent(BaseModel):
    chapter_index: int
    title: str
    paragraphs: List[str]
    calculated_lexile: int
    cefr_match_rate: float
    annotations: List[WordAnnotation]
    grammar_notes: List[str]
    quizzes: List[QuizQuestion]
    parent_prompt: Optional[str] = None
    status: Literal["DRAFT", "QA_FAILED", "APPROVED"]


class IllustrationAsset(BaseModel):
    asset_id: str
    chapter_index: int
    page_number: int
    prompt_used: str
    image_local_path: str
    vision_qa_passed: bool
    vision_qa_feedback: str


# ---------------------------------------------------------------------------
# Agent 4 / Agent 5 structured outputs (SPEC §4 agent table)
# ---------------------------------------------------------------------------

class QAReport(BaseModel):
    """Agent 4 (Linguistic QA Critic) output."""

    passed: bool
    lexile: int
    out_of_level_words: List[str] = Field(default_factory=list)
    rewrite_instructions: str = ""
    feedback: str = ""
    cefr_match_rate: float = 0.0
    flesch_kincaid_grade: float = 0.0
    retry_count: int = 0


class PedagogyData(BaseModel):
    """Agent 5 (Pedagogy Designer) output."""

    annotations: List[WordAnnotation] = Field(default_factory=list)
    grammar_notes: List[str] = Field(default_factory=list)
    quizzes: List[QuizQuestion] = Field(default_factory=list)
    parent_prompt: Optional[str] = None


# ---------------------------------------------------------------------------
# API request / response envelopes
# ---------------------------------------------------------------------------

class OnboardingAnswers(BaseModel):
    """Raw wizard answers before Agent 1 (Router) maps to BookConfig."""

    target_audience: Literal["preschool", "primary", "high_school", "university_exam"]
    proficiency_system: Literal["CEFR", "LEXILE"]
    proficiency_value: str
    learning_goal: str
    character_profile: str
    art_style: str
    target_pages: int = Field(default=8, ge=4, le=40)
    # Optional hints; Router Agent may override render_mode
    # Accepts ACADEMIC_READER alias → GRADED_READER
    preferred_render_mode: Optional[Literal["PICTURE_BOOK", "GRADED_READER"]] = None

    @field_validator("target_audience", mode="before")
    @classmethod
    def _coerce_audience(cls, v: Any) -> str:
        return normalize_audience(str(v))

    @field_validator("preferred_render_mode", mode="before")
    @classmethod
    def _coerce_preferred_mode(cls, v: Any) -> Any:
        if v is None or v == "":
            return None
        return normalize_render_mode(str(v))


class OutlineConfirmRequest(BaseModel):
    """User may optionally submit an edited outline when confirming."""

    outline: Optional[BookOutline] = None
    confirmed: bool = True


class AnchorConfirmRequest(BaseModel):
    confirmed: bool = True
    regenerate: bool = False


class IllustrationRedrawRequest(BaseModel):
    """Partial redraw of one illustration (Mode C / SPEC §5.2)."""

    prompt_override: Optional[str] = None
    page_number: Optional[int] = None
    asset_id: Optional[str] = None


class BlockRewriteRequest(BaseModel):
    """Partial paragraph rewrite (阅读书本生成器.md §4 / Mode C)."""

    instruction: Optional[str] = None
    text: Optional[str] = None  # direct replacement when provided


class BlockRegenerateImageRequest(BaseModel):
    """Alias body for block-scoped illustration redraw."""

    prompt_override: Optional[str] = None


class PdfExportResponse(BaseModel):
    """STATE_9 export result."""

    job_id: str
    state: JobState
    pdf_path: str
    pdf_url: str
    expected_min_pages: int
    print_html_path: Optional[str] = None


class JobEventSchema(BaseModel):
    id: int
    job_id: str
    state: JobState
    event_type: str
    message: str
    created_at: str


class JobCreateResponse(BaseModel):
    job_id: str
    state: JobState


class JobStatusResponse(BaseModel):
    job_id: str
    state: JobState
    config: Optional[BookConfig] = None
    outline: Optional[BookOutline] = None
    chapters: List[ChapterContent] = Field(default_factory=list)
    character_anchor_path: Optional[str] = None
    events: List[JobEventSchema] = Field(default_factory=list)


class BookPayload(BaseModel):
    """Full book payload for preview / PDF compilation."""

    job_id: str
    state: JobState
    config: Optional[BookConfig] = None
    outline: Optional[BookOutline] = None
    chapters: List[ChapterContent] = Field(default_factory=list)
    illustrations: List[IllustrationAsset] = Field(default_factory=list)
    character_anchor_path: Optional[str] = None
