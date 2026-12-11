"use client";

import Link from "next/link";
import { BookOpen, GraduationCap, Sparkles } from "lucide-react";

/**
 * Zero-wait demo books for pitch / visitor browsing (seeded on API lifespan).
 */
export function DemoBookShortcuts() {
  return (
    <div className="mt-6 animate-fade-up">
      <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-moss">
        <Sparkles className="h-3.5 w-3.5" />
        直接预览成品样书
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Link
          href="/book/demo-picture-001"
          className="group flex items-start gap-3 rounded-2xl border border-paper-line bg-paper-raised/90 p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-moss/40 hover:shadow-md"
        >
          <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-moss-mist text-moss">
            <BookOpen className="h-5 w-5" />
          </span>
          <span className="min-w-0">
            <span className="block font-display text-base font-semibold text-ink group-hover:text-moss-deep">
              5 岁恐龙绘本样书
            </span>
            <span className="mt-1 block text-xs leading-relaxed text-ink-muted">
              沉浸全幅绘本版 · demo-picture-001 · 零等待翻页体验
            </span>
          </span>
        </Link>
        <Link
          href="/book/demo-graded-001"
          className="group flex items-start gap-3 rounded-2xl border border-paper-line bg-paper-raised/90 p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-moss/40 hover:shadow-md"
        >
          <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-moss-mist text-moss">
            <GraduationCap className="h-5 w-5" />
          </span>
          <span className="min-w-0">
            <span className="block font-display text-base font-semibold text-ink group-hover:text-moss-deep">
              雅思 B2 精读样书
            </span>
            <span className="mt-1 block text-xs leading-relaxed text-ink-muted">
              学术双栏精读版 · demo-graded-001 · 生词侧栏与自测
            </span>
          </span>
        </Link>
      </div>
    </div>
  );
}
