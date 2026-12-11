import type { RenderMode, TargetAudience } from "@/lib/types";

/** Product-facing Chinese labels — never show raw backend enums in UI. */
export const RENDER_MODE_LABELS: Record<RenderMode, string> = {
  PICTURE_BOOK: "沉浸全幅绘本版",
  GRADED_READER: "学术双栏精读版",
};

export const AUDIENCE_LABELS: Record<TargetAudience, string> = {
  preschool: "幼龄学前",
  primary: "小学低年级",
  high_school: "初高中",
  university_exam: "四六级 / 雅思留学",
};

export function renderModeLabel(mode: RenderMode | string | null | undefined): string {
  if (!mode) return "—";
  return RENDER_MODE_LABELS[mode as RenderMode] ?? String(mode);
}

export function audienceLabel(
  audience: TargetAudience | string | null | undefined,
): string {
  if (!audience) return "—";
  return AUDIENCE_LABELS[audience as TargetAudience] ?? String(audience);
}
