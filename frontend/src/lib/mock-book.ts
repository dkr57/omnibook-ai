import type {
  BookConfig,
  BookPayload,
  ChapterContent,
  IllustrationAsset,
  IllustrationRedrawRequest,
} from "./types";

export const MOCK_JOB_ID = "demo-picture-001";

export const mockPictureConfig: BookConfig = {
  job_id: MOCK_JOB_ID,
  target_audience: "preschool",
  render_mode: "PICTURE_BOOK",
  proficiency_system: "LEXILE",
  proficiency_value: "220L",
  learning_goal: "睡前勇气培养",
  character_profile:
    "Luna, a soft indigo fox cub with a cream scarf and curious golden eyes",
  art_style: "水彩手绘童书风",
  target_pages: 12,
};

export const mockGradedConfig: BookConfig = {
  job_id: "demo-graded-001",
  target_audience: "university_exam",
  render_mode: "GRADED_READER",
  proficiency_system: "CEFR",
  proficiency_value: "B2",
  learning_goal: "雅思阅读同源训练",
  character_profile: "A thoughtful young researcher exploring coastal archives",
  art_style: "极简扁平学术插画",
  target_pages: 16,
};

/** Soft watercolor-style SVG mock for picture-book pages. */
export function mockIllustrationDataUrl(
  label: string,
  tone: "warm" | "cool" | "moss" = "moss",
): string {
  const palettes = {
    warm: { a: "#d8ebe6", b: "#eef1f0", c: "#c4a35a" },
    cool: { a: "#d7e4d9", b: "#e8eef2", c: "#5b8fa8" },
    moss: { a: "#d7e4d9", b: "#eef1f0", c: "#3a5a40" },
  } as const;
  const p = palettes[tone];
  const safe = encodeURIComponent(label.slice(0, 42));
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="900" viewBox="0 0 1200 900">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${p.a}"/>
      <stop offset="100%" stop-color="${p.b}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="900" fill="url(#sky)"/>
  <ellipse cx="600" cy="720" rx="420" ry="90" fill="${p.c}" opacity="0.18"/>
  <circle cx="320" cy="360" r="110" fill="${p.c}" opacity="0.55"/>
  <circle cx="780" cy="300" r="70" fill="#f7f8f7" opacity="0.85"/>
  <path d="M180 620 Q420 480 640 580 T1080 540" fill="none" stroke="${p.c}" stroke-width="8" opacity="0.35"/>
  <text x="600" y="820" text-anchor="middle" font-family="Georgia, serif" font-size="28" fill="#16232e">${safe}</text>
</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function pictureChapters(): ChapterContent[] {
  return [
    {
      chapter_index: 1,
      title: "The Soft Night Path",
      paragraphs: [
        "Luna held her scarf tight. The moon made a silver path through the trees.",
        "She took one brave step. Then another. The night felt friendly now.",
      ],
      calculated_lexile: 210,
      cefr_match_rate: 0.96,
      annotations: [
        {
          word: "brave",
          phonetic: "/breɪv/",
          pos: "adj.",
          definition_cn: "勇敢的",
          context_sentence: "She took one brave step.",
          level_tag: "TARGET",
        },
        {
          word: "path",
          phonetic: "/pɑːθ/",
          pos: "n.",
          definition_cn: "小路；路径",
          context_sentence: "The moon made a silver path.",
          level_tag: "TARGET",
        },
      ],
      grammar_notes: [],
      quizzes: [],
      parent_prompt: "Ask your child: When did you feel brave today?",
      status: "APPROVED",
    },
    {
      chapter_index: 2,
      title: "A Tiny Star Friend",
      paragraphs: [
        "A tiny star blinked twice. Luna whispered hello and shared her cream scarf.",
        "Together they followed the soft path until the dark felt like a story.",
      ],
      calculated_lexile: 225,
      cefr_match_rate: 0.95,
      annotations: [
        {
          word: "whispered",
          phonetic: "/ˈwɪs.pəd/",
          pos: "v.",
          definition_cn: "低声说",
          context_sentence: "Luna whispered hello.",
          level_tag: "TARGET",
        },
      ],
      grammar_notes: [],
      quizzes: [],
      parent_prompt: "Ask: What would you share with a new friend at night?",
      status: "APPROVED",
    },
  ];
}

function gradedChapters(): ChapterContent[] {
  return [
    {
      chapter_index: 1,
      title: "Chapter 1: Salt and Signal",
      paragraphs: [
        "Along the pier, researchers began to scrutinize the fading tide charts with unusual care.",
        "The archive suggested that coastal storms were no longer ephemeral events but a recurring pattern demanding mitigation.",
        "What once looked like noise in the data now resembled a clear signal — one the team could no longer ignore.",
      ],
      calculated_lexile: 1040,
      cefr_match_rate: 0.88,
      annotations: [
        {
          word: "scrutinize",
          phonetic: "/ˈskruː.tɪ.naɪz/",
          pos: "v.",
          definition_cn: "仔细检查；端详",
          context_sentence:
            "Researchers began to scrutinize the fading tide charts.",
          level_tag: "TARGET",
        },
        {
          word: "ephemeral",
          phonetic: "/ɪˈfem.ər.əl/",
          pos: "adj.",
          definition_cn: "短暂的；转瞬即逝的",
          context_sentence: "Storms were no longer ephemeral events.",
          level_tag: "OUT_OF_LEVEL",
        },
        {
          word: "mitigation",
          phonetic: "/ˌmɪt.ɪˈɡeɪ.ʃən/",
          pos: "n.",
          definition_cn: "缓解；减轻",
          context_sentence: "A recurring pattern demanding mitigation.",
          level_tag: "TARGET",
        },
      ],
      grammar_notes: [
        "“no longer … but …” contrasts a discarded assumption with a revised claim.",
        "“What once looked like … now resembled …” frames a reinterpretation of evidence.",
      ],
      quizzes: [
        {
          question: "What did the archive suggest about coastal storms?",
          options: [
            "They were rare and unpredictable.",
            "They formed a recurring pattern needing mitigation.",
            "They had stopped entirely.",
            "They only affected inland cities.",
          ],
          correct_index: 1,
          explanation:
            "The text states storms were a recurring pattern demanding mitigation.",
        },
        {
          question: "Why did the team scrutinize the tide charts?",
          options: [
            "To decorate the pier.",
            "Because the charts looked unusually important to re-examine.",
            "To erase historical records.",
            "Because storms had already ended.",
          ],
          correct_index: 1,
          explanation:
            "They scrutinized the charts with unusual care as patterns emerged.",
        },
      ],
      parent_prompt: null,
      status: "APPROVED",
    },
    {
      chapter_index: 2,
      title: "Chapter 2: The Quiet Protocol",
      paragraphs: [
        "By dawn, the lab adopted a quiet protocol: log every anomaly, compare it with prior seasons, and refuse convenient explanations.",
        "The youngest researcher argued that vigilance itself was a form of coastal literacy — a skill as practical as reading a map.",
      ],
      calculated_lexile: 1080,
      cefr_match_rate: 0.86,
      annotations: [
        {
          word: "protocol",
          phonetic: "/ˈprəʊ.tə.kɒl/",
          pos: "n.",
          definition_cn: "规程；协议",
          context_sentence: "The lab adopted a quiet protocol.",
          level_tag: "TARGET",
        },
        {
          word: "anomaly",
          phonetic: "/əˈnɒm.ə.li/",
          pos: "n.",
          definition_cn: "异常；反常现象",
          context_sentence: "Log every anomaly.",
          level_tag: "OUT_OF_LEVEL",
        },
        {
          word: "vigilance",
          phonetic: "/ˈvɪdʒ.ɪ.ləns/",
          pos: "n.",
          definition_cn: "警觉；警惕",
          context_sentence: "Vigilance itself was a form of coastal literacy.",
          level_tag: "TARGET",
        },
      ],
      grammar_notes: [
        "Apposition after the colon lists coordinated actions in a protocol.",
        "“argue that X itself was Y” elevates an abstract quality into a concrete skill claim.",
      ],
      quizzes: [
        {
          question: "What did the quiet protocol require?",
          options: [
            "Ignoring odd readings.",
            "Logging anomalies and comparing seasons.",
            "Deleting prior season data.",
            "Closing the pier permanently.",
          ],
          correct_index: 1,
          explanation:
            "They logged every anomaly and compared it with prior seasons.",
        },
      ],
      parent_prompt: null,
      status: "APPROVED",
    },
  ];
}

function pictureIllustrations(jobId: string): IllustrationAsset[] {
  return [
    {
      asset_id: `${jobId}-ill-1`,
      chapter_index: 1,
      page_number: 1,
      prompt_used: "Indigo fox cub on a moonlit forest path, watercolor",
      image_local_path: mockIllustrationDataUrl("Page 1 · Soft Night Path", "cool"),
      vision_qa_passed: true,
      vision_qa_feedback: "mock ok",
    },
    {
      asset_id: `${jobId}-ill-2`,
      chapter_index: 2,
      page_number: 2,
      prompt_used: "Fox cub greeting a tiny blinking star, soft night sky",
      image_local_path: mockIllustrationDataUrl("Page 2 · Tiny Star Friend", "warm"),
      vision_qa_passed: true,
      vision_qa_feedback: "mock ok",
    },
  ];
}

function gradedIllustrations(jobId: string): IllustrationAsset[] {
  return [
    {
      asset_id: `${jobId}-ill-1`,
      chapter_index: 1,
      page_number: 1,
      prompt_used: "Minimal pier at dusk, teal ink wash, researchers",
      image_local_path: mockIllustrationDataUrl("Ch.1 · Salt and Signal", "cool"),
      vision_qa_passed: true,
      vision_qa_feedback: "mock ok",
    },
    {
      asset_id: `${jobId}-ill-2`,
      chapter_index: 2,
      page_number: 3,
      prompt_used: "Quiet coastal lab at dawn, flat academic illustration",
      image_local_path: mockIllustrationDataUrl("Ch.2 · Quiet Protocol", "moss"),
      vision_qa_passed: true,
      vision_qa_feedback: "mock ok",
    },
  ];
}

export function getMockBook(jobId: string): BookPayload {
  const isGraded =
    jobId.includes("graded") ||
    jobId.includes("exam") ||
    jobId.includes("b2") ||
    jobId.includes("ielts");

  if (isGraded) {
    const chapters = gradedChapters();
    return {
      job_id: jobId,
      state: "INTERACTIVE_PREVIEW_EDIT",
      config: { ...mockGradedConfig, job_id: jobId },
      outline: {
        book_title: "Salt and Signal",
        subtitle: "A graded coastal reading for CEFR B2",
        cover_prompt: "Minimal pier at dusk, teal ink wash",
        character_sheet_prompt: "Young researcher, soft navy coat",
        chapters: [
          {
            chapter_index: 1,
            title: "Salt and Signal",
            page_range: "Page 1-3",
            summary: "Tide charts reveal a recurring storm pattern.",
            key_vocabulary: ["scrutinize", "ephemeral", "mitigation"],
            visual_scene_brief: "Researchers under a pier lamp",
          },
          {
            chapter_index: 2,
            title: "The Quiet Protocol",
            page_range: "Page 4-6",
            summary: "The lab formalizes vigilance as coastal literacy.",
            key_vocabulary: ["protocol", "anomaly", "vigilance"],
            visual_scene_brief: "Dawn lab with tide logs",
          },
        ],
      },
      chapters,
      illustrations: gradedIllustrations(jobId),
      character_anchor_path: null,
    };
  }

  const chapters = pictureChapters();
  return {
    job_id: jobId,
    state: "INTERACTIVE_PREVIEW_EDIT",
    config: { ...mockPictureConfig, job_id: jobId },
    outline: {
      book_title: "Luna’s Soft Night Path",
      subtitle: "A courage bedtime story",
      cover_prompt: "Indigo fox cub under moonlight",
      character_sheet_prompt: "Cute indigo fox cub, cream scarf",
      chapters: [
        {
          chapter_index: 1,
          title: "The Soft Night Path",
          page_range: "Page 1-2",
          summary: "Luna takes brave steps into the friendly night.",
          key_vocabulary: ["brave", "moon", "path"],
          visual_scene_brief: "Fox cub on a moonlit forest path",
        },
        {
          chapter_index: 2,
          title: "A Tiny Star Friend",
          page_range: "Page 3-4",
          summary: "Luna meets a blinking star and shares her scarf.",
          key_vocabulary: ["whispered", "star", "friend"],
          visual_scene_brief: "Fox cub and star on a soft path",
        },
      ],
    },
    chapters,
    illustrations: pictureIllustrations(jobId),
    character_anchor_path: null,
  };
}

/** Offline stub for partial redraw — updates one asset path only. */
export function mockRedrawIllustration(
  payload: BookPayload,
  body: IllustrationRedrawRequest,
): BookPayload {
  const stamp = Date.now();
  let matched = false;
  const illustrations = payload.illustrations.map((asset) => {
    const matchAsset = Boolean(body.asset_id && asset.asset_id === body.asset_id);
    const matchPage =
      body.page_number != null && asset.page_number === body.page_number;
    // Prefer asset_id when provided; otherwise match page_number.
    const hit = body.asset_id ? matchAsset : matchPage || matchAsset;
    if (!hit) return asset;
    matched = true;
    const label = `Redraw · p${asset.page_number} · ${stamp % 10000}`;
    return {
      ...asset,
      prompt_used: body.prompt_override?.trim() || asset.prompt_used,
      image_local_path: mockIllustrationDataUrl(label, "warm"),
      vision_qa_feedback: `offline redraw @ ${stamp}`,
    };
  });

  if (!matched) {
    const page = body.page_number ?? 1;
    illustrations.push({
      asset_id: body.asset_id ?? `${payload.job_id}-ill-${page}`,
      chapter_index: page,
      page_number: page,
      prompt_used: body.prompt_override ?? "offline redraw",
      image_local_path: mockIllustrationDataUrl(`Redraw · p${page}`, "warm"),
      vision_qa_passed: true,
      vision_qa_feedback: "offline stub",
    });
  }

  return { ...payload, illustrations };
}

/** Average measured Lexile across chapters for toolbar badge. */
export function averageLexile(chapters: ChapterContent[]): number | null {
  if (!chapters.length) return null;
  const sum = chapters.reduce((acc, c) => acc + (c.calculated_lexile || 0), 0);
  return Math.round(sum / chapters.length);
}

export function modeBadgeLabel(
  mode: BookConfig["render_mode"] | undefined,
  config: BookConfig | null | undefined,
  lexile: number | null,
): string {
  const modeLabel =
    mode === "PICTURE_BOOK" ? "PICTURE BOOK" : "GRADED READER";
  if (!config) return modeLabel;
  const lex =
    lexile != null ? `实测 Lexile ${lexile}L` : "实测 Lexile —";
  return `${modeLabel} · ${config.proficiency_system} ${config.proficiency_value} · ${lex}`;
}
