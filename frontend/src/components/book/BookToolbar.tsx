"use client";

import { FileDown, Highlighter, Layers, Loader2, Printer } from "lucide-react";

export interface BookToolbarProps {
  jobId: string;
  modeBadge?: string;
  vocabHighlight: boolean;
  onToggleVocab: () => void;
  onExportPdf?: () => void;
  exporting?: boolean;
  offline?: boolean;
}

export function BookToolbar({
  jobId,
  modeBadge = "GRADED READER · CEFR B2 · 实测 Lexile —",
  vocabHighlight,
  onToggleVocab,
  onExportPdf,
  exporting = false,
  offline = false,
}: BookToolbarProps) {
  return (
    <header className="no-print sticky top-0 z-20 border-b border-paper-line/80 bg-paper-raised/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 px-4 py-3 sm:px-6">
        <div className="mr-auto flex min-w-0 items-center gap-3">
          <a
            href="/"
            className="font-display text-lg font-semibold tracking-tight text-ink hover:text-moss"
          >
            OmniBook
          </a>
          <span className="hidden truncate rounded-full bg-moss-mist px-3 py-1 text-xs font-semibold text-moss-deep sm:inline-flex sm:items-center sm:gap-1.5">
            <Layers className="h-3.5 w-3.5" />
            {modeBadge}
          </span>
          {offline ? (
            <span className="hidden rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800 sm:inline">
              offline mock
            </span>
          ) : null}
        </div>

        <p className="order-last w-full text-[11px] text-ink-muted sm:order-none sm:w-auto">
          job · {jobId}
        </p>

        <button
          type="button"
          onClick={onToggleVocab}
          aria-pressed={vocabHighlight}
          className={`btn-ghost ${
            vocabHighlight ? "border-lexile-target/50 bg-lexile-target/10" : ""
          }`}
        >
          <Highlighter className="h-4 w-4" />
          词汇高亮
          <span
            className={`ml-1 inline-block h-2 w-2 rounded-full ${
              vocabHighlight ? "bg-lexile-target" : "bg-ink-muted/40"
            }`}
          />
        </button>

        <a
          href={`/print/${jobId}`}
          target="_blank"
          rel="noreferrer"
          className="btn-ghost"
          title="打开打印专用路由"
        >
          <Printer className="h-4 w-4" />
          <span className="hidden sm:inline">打印预览</span>
        </a>

        <button
          type="button"
          className="btn-primary"
          disabled={exporting}
          onClick={onExportPdf}
        >
          {exporting ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <FileDown className="h-4 w-4" />
          )}
          导出 PDF
        </button>
      </div>

      <div className="mx-auto flex max-w-6xl gap-4 overflow-x-auto px-4 pb-2 text-[11px] text-ink-muted sm:px-6 sm:hidden">
        <span className="whitespace-nowrap rounded-full bg-moss-mist px-2.5 py-0.5 font-semibold text-moss-deep">
          {modeBadge}
        </span>
      </div>
    </header>
  );
}
