import type { ReactNode } from "react";
import type { WordAnnotation } from "@/lib/types";

type HighlightSegment = {
  text: string;
  annotation?: WordAnnotation;
};

/**
 * Split paragraph text so TARGET / OUT_OF_LEVEL words can be wrapped for highlight.
 * Longer words matched first to avoid partial overlaps.
 */
export function segmentByAnnotations(
  text: string,
  annotations: WordAnnotation[],
): HighlightSegment[] {
  if (!text || !annotations.length) return [{ text }];

  const unique = [...annotations]
    .filter((a) => a.word?.trim())
    .sort((a, b) => b.word.length - a.word.length);

  const escaped = unique.map((a) =>
    a.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
  );
  if (!escaped.length) return [{ text }];

  const re = new RegExp(`\\b(${escaped.join("|")})\\b`, "gi");
  const byLower = new Map(
    unique.map((a) => [a.word.toLowerCase(), a] as const),
  );

  const parts: HighlightSegment[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  while ((match = re.exec(text)) !== null) {
    if (match.index > last) {
      parts.push({ text: text.slice(last, match.index) });
    }
    const raw = match[0];
    parts.push({
      text: raw,
      annotation: byLower.get(raw.toLowerCase()),
    });
    last = match.index + raw.length;
  }
  if (last < text.length) {
    parts.push({ text: text.slice(last) });
  }
  return parts.length ? parts : [{ text }];
}

export function renderHighlightedText(
  text: string,
  annotations: WordAnnotation[],
  enabled: boolean,
): ReactNode {
  if (!enabled) return text;
  const parts = segmentByAnnotations(text, annotations);
  return parts.map((part, i) => {
    if (!part.annotation) {
      return <span key={i}>{part.text}</span>;
    }
    const tag = part.annotation.level_tag;
    const cls = tag === "OUT_OF_LEVEL" ? "vocab-out" : "vocab-target";
    const tip = [
      part.annotation.word,
      part.annotation.phonetic,
      part.annotation.pos,
      part.annotation.definition_cn,
    ]
      .filter(Boolean)
      .join(" · ");
    return (
      <mark
        key={i}
        className={`${cls} cursor-help rounded-sm px-0.5`}
        title={tip}
      >
        {part.text}
      </mark>
    );
  });
}
