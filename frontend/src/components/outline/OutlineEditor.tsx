"use client";

import { Plus, Trash2 } from "lucide-react";
import type { BookOutline, ChapterOutline } from "@/lib/types";

type OutlineEditorProps = {
  outline: BookOutline;
  onChange: (next: BookOutline) => void;
  disabled?: boolean;
};

export function OutlineEditor({
  outline,
  onChange,
  disabled,
}: OutlineEditorProps) {
  function patch(partial: Partial<BookOutline>) {
    onChange({ ...outline, ...partial });
  }

  function updateChapter(index: number, partial: Partial<ChapterOutline>) {
    const chapters = outline.chapters.map((ch, i) =>
      i === index ? { ...ch, ...partial } : ch,
    );
    patch({ chapters });
  }

  function setVocab(index: number, raw: string) {
    const key_vocabulary = raw
      .split(/[,，、]/)
      .map((w) => w.trim())
      .filter(Boolean);
    updateChapter(index, { key_vocabulary });
  }

  function addChapter() {
    const nextIndex =
      outline.chapters.reduce((m, c) => Math.max(m, c.chapter_index), 0) + 1;
    const chapter: ChapterOutline = {
      chapter_index: nextIndex,
      title: `Chapter ${nextIndex}`,
      page_range: "",
      summary: "",
      key_vocabulary: [],
      visual_scene_brief: "",
    };
    patch({ chapters: [...outline.chapters, chapter] });
  }

  function removeChapter(index: number) {
    const chapters = outline.chapters
      .filter((_, i) => i !== index)
      .map((ch, i) => ({ ...ch, chapter_index: i + 1 }));
    patch({ chapters });
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block sm:col-span-2">
          <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-ink-muted">
            书名
          </span>
          <input
            disabled={disabled}
            value={outline.book_title}
            onChange={(e) => patch({ book_title: e.target.value })}
            className="w-full rounded-xl border border-paper-line bg-paper-raised px-3.5 py-2.5 font-display text-lg font-semibold text-ink outline-none transition focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
          />
        </label>
        <label className="block sm:col-span-2">
          <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-ink-muted">
            副标题
          </span>
          <input
            disabled={disabled}
            value={outline.subtitle}
            onChange={(e) => patch({ subtitle: e.target.value })}
            className="w-full rounded-xl border border-paper-line bg-paper-raised px-3.5 py-2.5 text-sm text-ink outline-none transition focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
          />
        </label>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-display text-lg font-semibold text-ink">
            章节与埋词
          </h3>
          <button
            type="button"
            className="btn-ghost !py-1.5 text-xs"
            disabled={disabled}
            onClick={addChapter}
          >
            <Plus className="h-3.5 w-3.5" />
            添加章节
          </button>
        </div>

        {outline.chapters.length === 0 ? (
          <p className="rounded-2xl bg-paper px-4 py-6 text-center text-sm text-ink-muted ring-1 ring-paper-line">
            暂无章节。可添加章节，或等待后端 Agent 2 生成大纲。
          </p>
        ) : null}

        <ol className="space-y-4">
          {outline.chapters.map((ch, index) => (
            <li
              key={`${ch.chapter_index}-${index}`}
              className="rounded-2xl border border-paper-line bg-paper p-4 sm:p-5"
            >
              <div className="mb-3 flex items-start justify-between gap-3">
                <span className="inline-flex h-7 min-w-7 items-center justify-center rounded-full bg-moss px-2 text-xs font-semibold text-paper-raised">
                  {ch.chapter_index}
                </span>
                <button
                  type="button"
                  className="rounded-lg p-1.5 text-ink-muted transition hover:bg-paper-raised hover:text-ink disabled:opacity-40"
                  disabled={disabled || outline.chapters.length <= 1}
                  onClick={() => removeChapter(index)}
                  aria-label="删除章节"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block sm:col-span-2">
                  <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    章节标题
                  </span>
                  <input
                    disabled={disabled}
                    value={ch.title}
                    onChange={(e) =>
                      updateChapter(index, { title: e.target.value })
                    }
                    className="w-full rounded-xl border border-paper-line bg-paper-raised px-3 py-2 text-sm font-medium text-ink outline-none focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
                  />
                </label>

                <label className="block">
                  <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    页码范围
                  </span>
                  <input
                    disabled={disabled}
                    value={ch.page_range}
                    onChange={(e) =>
                      updateChapter(index, { page_range: e.target.value })
                    }
                    placeholder="Page 1-2"
                    className="w-full rounded-xl border border-paper-line bg-paper-raised px-3 py-2 text-sm text-ink outline-none focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
                  />
                </label>

                <label className="block">
                  <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    目标词汇（逗号分隔）
                  </span>
                  <input
                    disabled={disabled}
                    value={ch.key_vocabulary.join(", ")}
                    onChange={(e) => setVocab(index, e.target.value)}
                    placeholder="brave, night, soft"
                    className="w-full rounded-xl border border-paper-line bg-paper-raised px-3 py-2 text-sm text-ink outline-none focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
                  />
                </label>

                <label className="block sm:col-span-2">
                  <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    章节摘要
                  </span>
                  <textarea
                    disabled={disabled}
                    rows={2}
                    value={ch.summary}
                    onChange={(e) =>
                      updateChapter(index, { summary: e.target.value })
                    }
                    className="w-full resize-y rounded-xl border border-paper-line bg-paper-raised px-3 py-2 text-sm leading-relaxed text-ink outline-none focus:border-moss focus:ring-2 focus:ring-moss/20 disabled:opacity-60"
                  />
                </label>

                {ch.key_vocabulary.length > 0 ? (
                  <div className="sm:col-span-2">
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      词汇分配预览
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {ch.key_vocabulary.map((w) => (
                        <span
                          key={w}
                          className="rounded-lg bg-moss-mist px-2 py-0.5 text-xs font-medium text-moss-deep"
                        >
                          {w}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
