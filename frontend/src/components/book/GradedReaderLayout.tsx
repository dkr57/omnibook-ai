"use client";

import { useState } from "react";
import { BookOpen, ChevronDown, ChevronUp, PenLine } from "lucide-react";
import type {
  BookPayload,
  ChapterContent,
  IllustrationAsset,
  QuizQuestion,
} from "@/lib/types";
import { resolveAssetUrl } from "@/lib/api";
import { EditableParagraph } from "./EditableParagraph";
import { RedrawableImage } from "./RedrawImageButton";

export type GradedReaderLayoutProps = {
  jobId: string;
  payload: BookPayload;
  vocabHighlight: boolean;
  onSaveParagraph: (
    chapterIndex: number,
    paragraphIndex: number,
    text: string,
  ) => Promise<void>;
  onRedraw: (args: {
    asset_id?: string;
    page_number: number;
    prompt_override?: string;
  }) => Promise<void>;
};

function illustrationForChapter(
  illustrations: IllustrationAsset[],
  chapter: ChapterContent,
): IllustrationAsset | undefined {
  return (
    illustrations.find((i) => i.chapter_index === chapter.chapter_index) ??
    illustrations.find((i) => i.page_number === chapter.chapter_index)
  );
}

function QuizBlock({ quiz, index }: { quiz: QuizQuestion; index: number }) {
  const [revealed, setRevealed] = useState(false);
  const [picked, setPicked] = useState<number | null>(null);

  return (
    <div className="rounded-xl border border-paper-line bg-paper p-4">
      <p className="text-sm font-medium text-ink">
        {index + 1}. {quiz.question}
      </p>
      <ul className="mt-3 space-y-2">
        {quiz.options.map((opt, oi) => {
          const selected = picked === oi;
          const correct = revealed && oi === quiz.correct_index;
          const wrong = revealed && selected && oi !== quiz.correct_index;
          return (
            <li key={oi}>
              <button
                type="button"
                onClick={() => setPicked(oi)}
                className={`w-full rounded-lg border px-3 py-2 text-left text-sm transition ${
                  correct
                    ? "border-moss/50 bg-moss-mist text-moss-deep"
                    : wrong
                      ? "border-amber-400/60 bg-amber-50 text-ink"
                      : selected
                        ? "border-moss/40 bg-paper-raised"
                        : "border-paper-line bg-paper-raised hover:border-moss/30"
                }`}
              >
                <span className="mr-2 text-ink-muted">
                  {String.fromCharCode(65 + oi)}.
                </span>
                {opt}
              </button>
            </li>
          );
        })}
      </ul>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="btn-ghost !px-3 !py-1.5 text-xs"
          onClick={() => setRevealed((v) => !v)}
        >
          {revealed ? "收起解析" : "查看解析"}
        </button>
        {revealed ? (
          <p className="text-xs leading-relaxed text-ink-muted">
            {quiz.explanation}
          </p>
        ) : null}
      </div>
    </div>
  );
}

/**
 * Mode B — ~70% main text + ~30% vocab sidebar; grammar + quizzes at chapter end.
 */
export function GradedReaderLayout({
  jobId,
  payload,
  vocabHighlight,
  onSaveParagraph,
  onRedraw,
}: GradedReaderLayoutProps) {
  const title = payload.outline?.book_title ?? "Graded Reader";

  return (
    <div className="space-y-12">
      <header className="animate-fade-up border-b border-paper-line pb-6">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">
          Graded Reader · Classic Serif Sidebar
        </p>
        <h1 className="mt-2 font-display text-3xl text-ink sm:text-4xl">
          {title}
        </h1>
        {payload.outline?.subtitle ? (
          <p className="mt-2 max-w-2xl text-sm text-ink-muted">
            {payload.outline.subtitle}
          </p>
        ) : null}
      </header>

      {payload.chapters.map((chapter, idx) => {
        const asset = illustrationForChapter(payload.illustrations, chapter);
        const imgSrc = asset
          ? resolveAssetUrl(
              asset.image_local_path,
              jobId,
              `page-${chapter.chapter_index}.png`,
            )
          : null;

        return (
          <section
            key={chapter.chapter_index}
            className="animate-fade-up"
            style={{ animationDelay: `${idx * 70}ms` }}
          >
            <div className="grid gap-6 lg:grid-cols-[7fr_3fr]">
              <div className="surface-card overflow-hidden">
                <RedrawableImage
                  jobId={jobId}
                  asset={asset}
                  pageNumber={asset?.page_number ?? chapter.chapter_index}
                  imageSrc={imgSrc}
                  alt={`${chapter.title} chapter art`}
                  className="h-48 w-full bg-paper sm:h-56"
                  imageClassName="h-48 sm:h-56"
                  onRedraw={onRedraw}
                />

                <div className="p-6 sm:p-8">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <h2 className="font-display text-2xl text-ink sm:text-3xl">
                      {chapter.title}
                    </h2>
                    <p className="text-[11px] text-ink-muted">
                      Lexile {chapter.calculated_lexile}L · CEFR match{" "}
                      {Math.round(chapter.cefr_match_rate * 100)}%
                    </p>
                  </div>

                  <div className="mt-6 space-y-5">
                    {chapter.paragraphs.map((para, pi) => (
                      <EditableParagraph
                        key={`${chapter.chapter_index}-${pi}`}
                        text={para}
                        annotations={chapter.annotations}
                        vocabHighlight={vocabHighlight}
                        className="font-reading text-base leading-7 text-ink sm:text-lg sm:leading-8"
                        onSave={(next) =>
                          onSaveParagraph(chapter.chapter_index, pi, next)
                        }
                      />
                    ))}
                  </div>

                  <p className="mt-6 flex items-center gap-1.5 text-[11px] text-ink-muted">
                    <PenLine className="h-3 w-3" />
                    双击段落可编辑 · 悬停插画可重绘
                  </p>

                  {chapter.grammar_notes.length > 0 ? (
                    <div className="mt-8 break-inside-avoid rounded-xl border border-paper-line bg-[color:var(--teal-soft)]/50 p-5">
                      <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[color:var(--teal-deep)]">
                        <BookOpen className="h-3.5 w-3.5" />
                        长难句语法解剖
                      </h3>
                      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
                        {chapter.grammar_notes.map((note, ni) => (
                          <li key={ni} className="flex gap-2">
                            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[color:var(--teal)]" />
                            <span>{note}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {chapter.quizzes.length > 0 ? (
                    <ChapterQuizzes quizzes={chapter.quizzes} />
                  ) : null}
                </div>
              </div>

              <aside className="surface-card h-fit p-5 lg:sticky lg:top-24">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-moss">
                  生词卡片
                </h3>
                <p className="mt-1 text-[11px] text-ink-muted">
                  TARGET 浅蓝 · OUT_OF_LEVEL 琥珀虚线
                </p>
                <ul className="mt-4 space-y-3">
                  {chapter.annotations.map((ann) => (
                    <li
                      key={`${ann.word}-${ann.level_tag}`}
                      className={`rounded-lg bg-paper p-3 ring-1 ring-paper-line ${
                        vocabHighlight
                          ? ann.level_tag === "OUT_OF_LEVEL"
                            ? "ring-lexile-out/40"
                            : "ring-lexile-target/40"
                          : ""
                      }`}
                    >
                      <p className="font-medium text-ink">
                        <span
                          className={
                            vocabHighlight
                              ? ann.level_tag === "OUT_OF_LEVEL"
                                ? "vocab-out"
                                : "vocab-target"
                              : undefined
                          }
                        >
                          {ann.word}
                        </span>{" "}
                        <span className="text-xs font-normal text-ink-muted">
                          {ann.phonetic} · {ann.pos}
                        </span>
                      </p>
                      <p className="mt-1 text-sm text-ink-muted">
                        {ann.definition_cn}
                      </p>
                      <p className="mt-1.5 text-[11px] italic text-ink-muted/80">
                        {ann.context_sentence}
                      </p>
                      <span
                        className={`mt-2 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          ann.level_tag === "OUT_OF_LEVEL"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-sky-100 text-sky-800"
                        }`}
                      >
                        {ann.level_tag}
                      </span>
                    </li>
                  ))}
                  {chapter.annotations.length === 0 ? (
                    <li className="text-sm text-ink-muted">本章暂无生词标注</li>
                  ) : null}
                </ul>
              </aside>
            </div>
          </section>
        );
      })}
    </div>
  );
}

function ChapterQuizzes({ quizzes }: { quizzes: QuizQuestion[] }) {
  const [open, setOpen] = useState(true);
  return (
    <div className="mt-8 break-inside-avoid">
      <button
        type="button"
        className="flex w-full items-center justify-between rounded-xl border border-paper-line bg-paper px-4 py-3 text-left"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="text-xs font-semibold uppercase tracking-wider text-moss">
          章节阅读理解自测 · {quizzes.length} 题
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 text-ink-muted" />
        ) : (
          <ChevronDown className="h-4 w-4 text-ink-muted" />
        )}
      </button>
      {open ? (
        <div className="mt-3 space-y-3">
          {quizzes.map((q, qi) => (
            <QuizBlock key={qi} quiz={q} index={qi} />
          ))}
        </div>
      ) : null}
    </div>
  );
}
