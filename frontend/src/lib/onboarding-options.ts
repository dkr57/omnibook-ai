/** Presets & blind-test copy for the dual-branch wizard. */

export const PICTURE_ART_STYLES = [
  {
    id: "watercolor",
    label: "水彩绘本",
    prompt:
      "Warm watercolor storybook illustration, soft washes, gentle ink outlines, cozy lighting",
  },
  {
    id: "claymation",
    label: "黏土动画",
    prompt:
      "Claymation stop-motion look, tactile sculpted characters, soft studio light, whimsical props",
  },
  {
    id: "crayon",
    label: "蜡笔手绘",
    prompt:
      "Crayon and colored-pencil children's drawing style, textured strokes, playful imperfect lines",
  },
  {
    id: "pixar",
    label: "皮克斯 3D",
    prompt:
      "Pixar-like 3D animated film still, expressive eyes, soft subsurface skin, cinematic lighting",
  },
] as const;

export const GRADED_ART_STYLES = [
  {
    id: "economist_flat",
    label: "极简扁平插画",
    prompt:
      "Economist-style minimal flat editorial illustration, restrained palette, clean geometry",
  },
  {
    id: "oxford_classic",
    label: "典藏书虫风",
    prompt:
      "Classic graded-reader cover art, muted serif-era engraving feel, scholarly warmth",
  },
  {
    id: "anime_light",
    label: "光影动漫风",
    prompt:
      "Makoto Shinkai-inspired anime lighting, luminous skies, detailed environments, soft bloom",
  },
  {
    id: "modern_editorial",
    label: "现代编辑插画",
    prompt:
      "Contemporary magazine editorial illustration, bold shapes, tasteful negative space",
  },
] as const;

export const TOPIC_PRESETS = [
  { id: "sci_fi", label: "科幻悬疑", goalHint: "科幻悬疑同源精读" },
  { id: "biz_tech", label: "商业科技", goalHint: "商业科技主题阅读训练" },
  { id: "humanities", label: "人文历史", goalHint: "人文历史主题阅读训练" },
  { id: "growth", label: "成长小说", goalHint: "成长小说主题精读" },
] as const;

export const EXAM_GOALS = [
  { id: "zhongkao", label: "中考英语", audience: "high_school" as const },
  { id: "gaokao", label: "高考英语", audience: "high_school" as const },
  { id: "cet4", label: "大学英语四级", audience: "university_exam" as const },
  { id: "cet6", label: "大学英语六级", audience: "university_exam" as const },
  { id: "ielts", label: "雅思 / 留学", audience: "university_exam" as const },
] as const;

export const CEFR_HINT_CARDS = [
  {
    level: "A2",
    title: "A2 基础",
    hint: "约中考中档 · 蓝思 ~400–600L",
  },
  {
    level: "B1",
    title: "B1 进阶",
    hint: "约高考中档 / 四级边缘 · ~600–800L",
  },
  {
    level: "B2",
    title: "B2 独立",
    hint: "四级稳过 / 六级起步 · 雅思 5.5–6.5 · ~800–1000L",
  },
  {
    level: "C1",
    title: "C1 熟练",
    hint: "六级高分 / 雅思 7.0+ · ~1000–1200L",
  },
  {
    level: "C2",
    title: "C2 精通",
    hint: "雅思 8.0+ / 学术原刊入门 · 1200L+",
  },
] as const;

/** Three sentences for parent blind pick → Lexile estimate (Branch A). */
export const BLIND_SENTENCES = [
  {
    id: "easy",
    lexile: "200L",
    text: "The little fox sat under the big tree. He looked at the red apple.",
  },
  {
    id: "mid",
    lexile: "400L",
    text: "Maya packed her yellow backpack and hurried to the library before the rain began.",
  },
  {
    id: "hard",
    lexile: "550L",
    text: "Although the map was faded, Leo carefully traced each path until he found the hidden garden gate.",
  },
] as const;

export const PAGE_OPTIONS_PICTURE = [6, 8, 12, 16] as const;
export const PAGE_OPTIONS_GRADED = [8, 12, 16, 24] as const;
