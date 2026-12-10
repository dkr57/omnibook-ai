/**
 * Re-export canonical contracts from lib/types (aligned with backend schemas).
 * Prefer importing from `@/lib/types` in new code.
 */

export type {
  TargetAudience,
  RenderMode,
  ProficiencySystem,
  LayoutTheme,
  WordLevelTag,
  ChapterStatus,
  JobState,
  BookConfig,
  ChapterOutline,
  BookOutline,
  WordAnnotation,
  QuizQuestion,
  ChapterContent,
  IllustrationAsset,
  OnboardingAnswers,
  OutlineConfirmRequest,
  AnchorConfirmRequest,
  IllustrationRedrawRequest,
  ParagraphRewriteRequest,
  ParagraphRewriteResponse,
  ExportPdfResponse,
  JobEventSchema,
  JobCreateResponse,
  JobStatusResponse,
  BookPayload,
  AudienceBranch,
  OnboardingBranch,
  OnboardingDraft,
} from "@/lib/types";

export {
  audienceToBranch,
  defaultRenderMode,
  layoutThemeForMode,
  jobProgressPercent,
  PIPELINE_ORDER,
  draftToOnboardingAnswers,
} from "@/lib/types";
