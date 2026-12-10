"use client";

import { useEffect, useMemo, useState } from "react";
import { api, resolveAssetUrl } from "@/lib/api";
import { averageLexile, modeBadgeLabel } from "@/lib/mock-book";
import type { BookPayload, RenderMode } from "@/lib/types";
import { renderHighlightedText } from "@/lib/vocab-highlight";

type PrintLayoutProps = {
  jobId: string;
};

/**
 * Clean print-only layout for Playwright PDF compilation.
 * Cover → title page → TOC → body → back cover. No toolbar / chrome.
 */
export function PrintLayout({ jobId }: PrintLayoutProps) {
  const [payload, setPayload] = useState<BookPayload | null>(null);

  useEffect(() => {
    let cancelled = false;
    api.loadBookPreview(jobId).then((data) => {
      if (!cancelled) setPayload(data);
    });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  const mode: RenderMode =
    payload?.config?.render_mode ?? "GRADED_READER";
  const lex = payload ? averageLexile(payload.chapters) : null;
  const badge = modeBadgeLabel(mode, payload?.config, lex);
  const title = payload?.outline?.book_title ?? "Custom Reading Book";
  const subtitle = payload?.outline?.subtitle ?? "";

  const coverSrc = useMemo(() => {
    const first = payload?.illustrations?.[0];
    if (!first) return null;
    if (first.image_local_path.startsWith("data:")) return first.image_local_path;
    return resolveAssetUrl(first.image_local_path, jobId, "cover.png");
  }, [payload, jobId]);

  if (!payload) {
    return (
      <div className="print-root mx-auto max-w-[210mm] bg-white px-10 py-16 text-ink">
        <p className="text-sm text-ink-muted">Loading print layout…</p>
      </div>
    );
  }

  return (
    <div className="print-root mx-auto max-w-[210mm] bg-white text-ink print:max-w-none">
      {/* Cover */}
      <section className="print-page print-cover flex min-h-[100vh] flex-col items-center justify-center px-10 py-16 text-center">
        <p className="text-xs uppercase tracking-[0.28em] text-moss">
          OmniBook AI
        </p>
        <h1 className="mt-6 font-display text-4xl font-semibold leading-tight sm:text-5xl">
          {title}
        </h1>
        {subtitle ? (
          <p className="mt-4 max-w-md text-sm text-ink-muted">{subtitle}</p>
        ) : null}
        <div className="mt-10 overflow-hidden rounded-sm border border-paper-line shadow-page">
          {coverSrc ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={coverSrc}
              alt="Cover"
              className="h-64 w-48 object-cover sm:h-72 sm:w-52"
            />
          ) : (
            <div className="flex h-64 w-48 items-center justify-center bg-paper text-xs text-ink-muted sm:h-72 sm:w-52">
              Cover art
            </div>
          )}
        </div>
        <p className="mt-8 text-[11px] uppercase tracking-widest text-ink-muted">
          {badge}
        </p>
      </section>

      {/* Title / certification page */}
      <section className="print-page flex min-h-[100vh] flex-col justify-center px-12 py-16">
        <p className="text-xs uppercase tracking-[0.2em] text-moss">扉页</p>
        <h2 className="mt-4 font-display text-3xl">{title}</h2>
        {subtitle ? (
          <p className="mt-3 text-base text-ink-muted">{subtitle}</p>
        ) : null}
        <dl className="mt-10 space-y-3 text-sm">
          <div className="flex gap-4 border-b border-paper-line pb-2">
            <dt className="w-28 shrink-0 text-ink-muted">Job ID</dt>
            <dd className="font-mono text-xs">{jobId}</dd>
          </div>
          <div className="flex gap-4 border-b border-paper-line pb-2">
            <dt className="w-28 shrink-0 text-ink-muted">Audience</dt>
            <dd>{payload.config?.target_audience ?? "—"}</dd>
          </div>
          <div className="flex gap-4 border-b border-paper-line pb-2">
            <dt className="w-28 shrink-0 text-ink-muted">Learning goal</dt>
            <dd>{payload.config?.learning_goal ?? "—"}</dd>
          </div>
          <div className="flex gap-4 border-b border-paper-line pb-2">
            <dt className="w-28 shrink-0 text-ink-muted">Art style</dt>
            <dd>{payload.config?.art_style ?? "—"}</dd>
          </div>
        </dl>
        <div className="mt-10 inline-flex w-fit items-center rounded-full border border-moss/40 px-4 py-1.5 text-xs font-semibold text-moss">
          难度认证 · {badge}
        </div>
        <p className="mt-6 max-w-md text-xs leading-relaxed text-ink-muted">
          本册由 OmniBook AI 多智能体管线生成：文先图后定稿、语言难度量化闭环、
          跨页角色视觉锚定。仅供定制阅读与印刷导出使用。
        </p>
      </section>

      {/* TOC */}
      <section className="print-page px-12 py-16">
        <h2 className="font-display text-2xl">目录</h2>
        <ol className="mt-8 space-y-4 text-sm">
          {(payload.outline?.chapters ?? payload.chapters).map((ch, i) => {
            const titleText =
              "title" in ch ? ch.title : `Chapter ${i + 1}`;
            const pageHint =
              "page_range" in ch && ch.page_range
                ? ch.page_range
                : String(i + 3);
            return (
              <li
                key={"chapter_index" in ch ? ch.chapter_index : i}
                className="flex items-baseline justify-between gap-4 border-b border-dotted border-paper-line pb-2"
              >
                <span>
                  {typeof ch === "object" && "chapter_index" in ch
                    ? `${ch.chapter_index}. `
                    : ""}
                  {titleText}
                </span>
                <span className="shrink-0 text-ink-muted">{pageHint}</span>
              </li>
            );
          })}
        </ol>
      </section>

      {/* Body */}
      {payload.chapters.map((chapter) => {
        const asset =
          payload.illustrations.find(
            (ill) => ill.chapter_index === chapter.chapter_index,
          ) ??
          payload.illustrations.find(
            (ill) => ill.page_number === chapter.chapter_index,
          );
        const img =
          asset?.image_local_path?.startsWith("data:")
            ? asset.image_local_path
            : asset
              ? resolveAssetUrl(
                  asset.image_local_path,
                  jobId,
                  `page-${chapter.chapter_index}.png`,
                )
              : null;

        if (mode === "PICTURE_BOOK") {
          return (
            <section
              key={chapter.chapter_index}
              className="print-page break-inside-avoid px-10 py-12"
            >
              <p className="text-[10px] uppercase tracking-widest text-moss">
                Spread {chapter.chapter_index}
              </p>
              <h2 className="mt-2 font-display text-2xl">{chapter.title}</h2>
              {img ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={img}
                  alt=""
                  className="mt-6 aspect-[4/3] w-full object-cover"
                />
              ) : null}
              <div className="mt-6 space-y-3 font-display text-lg leading-relaxed">
                {chapter.paragraphs.map((p, pi) => (
                  <p key={pi}>{p}</p>
                ))}
              </div>
              {chapter.parent_prompt ? (
                <div className="mt-8 break-inside-avoid rounded border border-paper-line bg-paper px-4 py-3 text-sm text-ink-muted">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-moss">
                    亲子互动
                  </p>
                  <p className="mt-1">{chapter.parent_prompt}</p>
                </div>
              ) : null}
            </section>
          );
        }

        return (
          <section
            key={chapter.chapter_index}
            className="print-page px-10 py-12"
          >
            {img ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={img}
                alt=""
                className="mb-6 aspect-[21/9] w-full object-cover"
              />
            ) : null}
            <h2 className="font-display text-2xl">{chapter.title}</h2>
            <p className="mt-1 text-[11px] text-ink-muted">
              Lexile {chapter.calculated_lexile}L · CEFR match{" "}
              {Math.round(chapter.cefr_match_rate * 100)}%
            </p>

            <div className="mt-6 grid gap-8 print:grid-cols-[7fr_3fr]">
              <div className="space-y-4 font-reading text-[15px] leading-7">
                {chapter.paragraphs.map((p, pi) => (
                  <p key={pi}>
                    {renderHighlightedText(p, chapter.annotations, false)}
                  </p>
                ))}
              </div>
              <aside className="break-inside-avoid space-y-3 text-xs">
                <p className="font-semibold uppercase tracking-wider text-moss">
                  Vocabulary
                </p>
                {chapter.annotations.map((ann) => (
                  <div
                    key={`${ann.word}-${ann.level_tag}`}
                    className="break-inside-avoid border-b border-paper-line pb-2"
                  >
                    <p className="font-medium">
                      {ann.word}{" "}
                      <span className="font-normal text-ink-muted">
                        {ann.phonetic}
                      </span>
                    </p>
                    <p className="text-ink-muted">{ann.definition_cn}</p>
                  </div>
                ))}
              </aside>
            </div>

            {chapter.grammar_notes.length > 0 ? (
              <div className="mt-8 break-inside-avoid border-t border-paper-line pt-6">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-moss">
                  Grammar notes
                </h3>
                <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-ink-soft">
                  {chapter.grammar_notes.map((n, i) => (
                    <li key={i}>{n}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {chapter.quizzes.length > 0 ? (
              <div className="mt-8 break-inside-avoid border-t border-paper-line pt-6">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-moss">
                  Comprehension
                </h3>
                <ol className="mt-3 space-y-4 text-sm">
                  {chapter.quizzes.map((q, qi) => (
                    <li key={qi} className="break-inside-avoid">
                      <p className="font-medium">
                        {qi + 1}. {q.question}
                      </p>
                      <ul className="mt-1 space-y-0.5 text-ink-muted">
                        {q.options.map((opt, oi) => (
                          <li key={oi}>
                            {String.fromCharCode(65 + oi)}. {opt}
                            {oi === q.correct_index ? " ✓" : ""}
                          </li>
                        ))}
                      </ul>
                      <p className="mt-1 text-xs text-ink-muted">
                        {q.explanation}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>
            ) : null}
          </section>
        );
      })}

      {/* Back cover */}
      <section className="print-page print-back flex min-h-[70vh] flex-col items-center justify-center px-10 py-16 text-center">
        <p className="font-display text-2xl text-moss">OmniBook AI</p>
        <p className="mt-3 max-w-sm text-xs leading-relaxed text-ink-muted">
          定制阅读 · 出版级排版 · 双模式路由
          <br />
          {title}
        </p>
        <p className="mt-10 text-[10px] uppercase tracking-[0.25em] text-ink-muted">
          End of book
        </p>
      </section>
    </div>
  );
}
