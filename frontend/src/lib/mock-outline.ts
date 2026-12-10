/**
 * Offline / demo outline when FastAPI is unreachable.
 * Shape matches backend `BookOutline` (schemas.py).
 */

import type { BookOutline, OnboardingAnswers } from "@/lib/types";

export function buildMockOutline(answers?: OnboardingAnswers | null): BookOutline {
  const picture =
    answers?.preferred_render_mode === "PICTURE_BOOK" ||
    answers?.target_audience === "preschool" ||
    answers?.target_audience === "primary";

  if (picture) {
    return {
      book_title: "Little Star Finds Courage",
      subtitle: "A gentle bedtime adventure",
      cover_prompt:
        "Soft watercolor children's book cover, cozy night sky, brave little character",
      character_sheet_prompt:
        answers?.character_profile ||
        "Friendly soft toy bear in a tiny astronaut scarf, three-view character sheet",
      chapters: [
        {
          chapter_index: 1,
          title: "A Soft Knock",
          page_range: "Page 1-2",
          summary: "The hero hears a gentle knock and peeks outside.",
          key_vocabulary: ["brave", "night", "soft"],
          visual_scene_brief: "Doorway glow, night sky, curious expression",
        },
        {
          chapter_index: 2,
          title: "Stars That Whisper",
          page_range: "Page 3-4",
          summary: "Friendly stars show a path across the quiet hill.",
          key_vocabulary: ["whisper", "path", "hill"],
          visual_scene_brief: "Hilltop path lit by soft starlight",
        },
        {
          chapter_index: 3,
          title: "Home Again",
          page_range: "Page 5-6",
          summary: "Courage found, the hero returns for a warm hug.",
          key_vocabulary: ["home", "hug", "courage"],
          visual_scene_brief: "Warm room, soft lamp, closing hug",
        },
      ],
    };
  }

  return {
    book_title: "Luna and the Midnight Map",
    subtitle: "A graded adventure of courage and curiosity",
    cover_prompt:
      "Economist-style minimal cover, celestial map silhouette, scholarly teal accents",
    character_sheet_prompt:
      answers?.character_profile ||
      "Teen apprentice astronomer with brass monocle, three-view reference",
    chapters: [
      {
        chapter_index: 1,
        title: "The Dusty Atlas",
        page_range: "Page 1-3",
        summary:
          "Luna finds a glowing celestial map and forms a first hypothesis.",
        key_vocabulary: ["scrutinize", "hypothesis", "orb"],
        visual_scene_brief: "Attic desk, glowing atlas, soft knock at the door",
      },
      {
        chapter_index: 2,
        title: "Signals in the Fog",
        page_range: "Page 4-6",
        summary:
          "Lantern signals lead Luna to a rival apprentice; they compare charts.",
        key_vocabulary: ["persist", "evidence", "navigate"],
        visual_scene_brief: "Foggy observatory path, lantern signals",
      },
      {
        chapter_index: 3,
        title: "Dawn Charts",
        page_range: "Page 7-9",
        summary:
          "At dawn they revise the missing constellation into a coded invitation.",
        key_vocabulary: ["revise", "constellation", "invitation"],
        visual_scene_brief: "Dawn observatory terrace, open star charts",
      },
    ],
  };
}
