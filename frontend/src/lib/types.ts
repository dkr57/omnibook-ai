/**
 * Shared types mirroring backend/app/schemas.py (SPEC §3).
 * Keep in sync with FastAPI Pydantic models.
 */

export type TargetAudience =
  | "preschool"
  | "primary"
  | "high_school"
  | "university_exam";

/** Dual-mode render routing — Mode A vs Mode B */
export type RenderMode = "PICTURE_BOOK" | "GRADED_READER";

export type ProficiencySystem = "CEFR" | "LEXILE";

export type LayoutTheme = "FULL_BLEED_PICTURE" | "CLASSIC_SERIF_SIDEBAR";

export type WordLevelTag = "TARGET" | "OUT_OF_LEVEL";

export type ChapterStatus = "DRAFT" | "QA_FAILED" | "APPROVED";

export type JobState =
  | "ONBOARDING_Q&A"
  | "OUTLINE_GENERATION"
  | "AWAITING_OUTLINE_CONFIRM"
  | "TEXT_GENERATION_LOOP"
  | "CHARACTER_ANCHOR_GEN"
  | "AWAITING_ANCHOR_CONFIRM"
  | "ILLUSTRATION_BATCH_GEN"
  | "INTERACTIVE_PREVIEW_EDIT"
  | "PDF_COMPILATION";

export interface BookConfig {
  job_id: string;
  target_audience: TargetAudience;
  render_mode: RenderMode;
  proficiency_system: ProficiencySystem;
  proficiency_value: string;
  learning_goal: string;
  character_profile: string;
  art_style: string;
  target_pages: number;
}

export interface ChapterOutline {
  chapter_index: number;
  title: string;
  page_range: string;
  summary: string;
  key_vocabulary: string[];
  visual_scene_brief: string;
}

export interface BookOutline {
  book_title: string;
  subtitle: string;
  cover_prompt: string;
  character_sheet_prompt: string;
  chapters: ChapterOutline[];
}

export interface WordAnnotation {
  word: string;
  phonetic: string;
  pos: string;
  definition_cn: string;
  context_sentence: string;
  level_tag: WordLevelTag;
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
}

export interface ChapterContent {
  chapter_index: number;
  title: string;
  paragraphs: string[];
  calculated_lexile: number;
  cefr_match_rate: number;
  annotations: WordAnnotation[];
  grammar_notes: string[];
  quizzes: QuizQuestion[];
  parent_prompt?: string | null;
  status: ChapterStatus;
}

export interface IllustrationAsset {
  asset_id: string;
  chapter_index: number;
  page_number: number;
  prompt_used: string;
  image_local_path: string;
  vision_qa_passed: boolean;
  vision_qa_feedback: string;
}

/** Raw wizard answers before Router maps to BookConfig */
export interface OnboardingAnswers {
  target_audience: TargetAudience;
  proficiency_system: ProficiencySystem;
  proficiency_value: string;
  learning_goal: string;
  character_profile: string;
  art_style: string;
  target_pages: number;
  preferred_render_mode?: RenderMode | null;
}

export interface OutlineConfirmRequest {
  outline?: BookOutline | null;
  confirmed?: boolean;
}

export interface AnchorConfirmRequest {
  confirmed?: boolean;
  regenerate?: boolean;
}

/** Partial redraw of one illustration (Mode C / SPEC §5.2). */
export interface IllustrationRedrawRequest {
  prompt_override?: string | null;
  page_number?: number | null;
  asset_id?: string | null;
}

/** Inline paragraph edit / rewrite (Mode C). */
export interface ParagraphRewriteRequest {
  text: string;
  instruction?: string | null;
  chapter_index: number;
  paragraph_index: number;
}

export interface ParagraphRewriteResponse {
  text: string;
  chapter_index: number;
  paragraph_index: number;
  chapter?: ChapterContent | null;
  offline?: boolean;
}

/** PDF export kickoff — Playwright compiles /print/[job_id]. */
export interface ExportPdfResponse {
  job_id: string;
  state?: JobState | string;
  pdf_url?: string | null;
  pdf_path?: string | null;
  message?: string;
  offline?: boolean;
}

export interface JobEventSchema {
  id: number;
  job_id: string;
  state: JobState;
  event_type: string;
  message: string;
  created_at: string;
}

export interface JobCreateResponse {
  job_id: string;
  state: JobState;
}

export interface JobStatusResponse {
  job_id: string;
  state: JobState;
  config?: BookConfig | null;
  outline?: BookOutline | null;
  chapters?: ChapterContent[];
  character_anchor_path?: string | null;
  events?: JobEventSchema[];
}

export interface BookPayload {
  job_id: string;
  state: JobState;
  config?: BookConfig | null;
  outline?: BookOutline | null;
  chapters: ChapterContent[];
  illustrations: IllustrationAsset[];
  character_anchor_path?: string | null;
}

/** Onboarding wizard branch — dual audience */
export type AudienceBranch = "storybook" | "exam_prep";

export function audienceToBranch(audience: TargetAudience): AudienceBranch {
  return audience === "preschool" || audience === "primary"
    ? "storybook"
    : "exam_prep";
}

export function defaultRenderMode(audience: TargetAudience): RenderMode {
  return audience === "preschool" || audience === "primary"
    ? "PICTURE_BOOK"
    : "GRADED_READER";
}

export function layoutThemeForMode(mode: RenderMode): LayoutTheme {
  return mode === "PICTURE_BOOK"
    ? "FULL_BLEED_PICTURE"
    : "CLASSIC_SERIF_SIDEBAR";
}

export const PIPELINE_ORDER: JobState[] = [
  "ONBOARDING_Q&A",
  "OUTLINE_GENERATION",
  "AWAITING_OUTLINE_CONFIRM",
  "TEXT_GENERATION_LOOP",
  "CHARACTER_ANCHOR_GEN",
  "AWAITING_ANCHOR_CONFIRM",
  "ILLUSTRATION_BATCH_GEN",
  "INTERACTIVE_PREVIEW_EDIT",
  "PDF_COMPILATION",
];

export function jobProgressPercent(state: JobState): number {
  const idx = PIPELINE_ORDER.indexOf(state);
  if (idx < 0) return 0;
  return Math.round((idx / (PIPELINE_ORDER.length - 1)) * 100);
}

/** Wizard UI branch labels (maps to preferred_render_mode). */
export type OnboardingBranch = "picture_book" | "graded_reader";

/** Client-side wizard draft before mapping to OnboardingAnswers. */
export interface OnboardingDraft {
  branch: OnboardingBranch | null;
  target_audience: TargetAudience | null;
  age_or_grade?: string;
  proficiency_system: ProficiencySystem | null;
  proficiency_value: string;
  learning_goal: string;
  character_profile: string;
  art_style: string;
  genre_preference?: string;
  target_pages: number;
  /** Blind short-passage pick id (Branch A). */
  blind_passage_id?: string;
  /** Know Lexile vs blind picker (Branch A). */
  lexile_mode?: "known" | "blind";
}

export function draftToOnboardingAnswers(
  draft: OnboardingDraft,
): OnboardingAnswers {
  if (!draft.target_audience || !draft.proficiency_system) {
    throw new Error("Incomplete onboarding draft");
  }
  const preferred: RenderMode =
    draft.branch === "picture_book" ? "PICTURE_BOOK" : "GRADED_READER";

  let learning_goal = draft.learning_goal.trim();
  if (draft.genre_preference) {
    learning_goal = learning_goal
      ? `${learning_goal} · 题材：${draft.genre_preference}`
      : `题材：${draft.genre_preference}`;
  }
  if (draft.age_or_grade) {
    learning_goal = learning_goal
      ? `${learning_goal} · 年龄/年级：${draft.age_or_grade}`
      : `年龄/年级：${draft.age_or_grade}`;
  }

  let proficiency_value = draft.proficiency_value.trim() || "BR";
  if (
    draft.proficiency_system === "LEXILE" &&
    proficiency_value &&
    !/l$/i.test(proficiency_value) &&
    /^\d+/.test(proficiency_value)
  ) {
    proficiency_value = `${proficiency_value.replace(/[^\d]/g, "")}L`;
  }

  return {
    target_audience: draft.target_audience,
    proficiency_system: draft.proficiency_system,
    proficiency_value,
    learning_goal: learning_goal || "定制阅读",
    character_profile: draft.character_profile.trim(),
    art_style: draft.art_style.trim(),
    target_pages: draft.target_pages,
    preferred_render_mode: preferred,
  };
}
