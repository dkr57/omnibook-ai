"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { averageLexile, modeBadgeLabel } from "@/lib/mock-book";
import type { BookPayload, RenderMode } from "@/lib/types";
import { BookToolbar } from "./BookToolbar";
import { GradedReaderLayout } from "./GradedReaderLayout";
import { PictureBookLayout } from "./PictureBookLayout";

type BookPreviewShellProps = {
  jobId: string;
  mode?: RenderMode;
};

export function BookPreviewShell({
  jobId,
  mode: modeProp,
}: BookPreviewShellProps) {
  const [payload, setPayload] = useState<BookPayload | null>(null);
  const [offline, setOffline] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [vocabHighlight, setVocabHighlight] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    api
      .loadBookPreview(jobId)
      .then((data) => {
        if (cancelled) return;
        setPayload(data);
        setOffline(Boolean(data.offline));
      })
      .catch((err) => {
        if (cancelled) return;
        setLoadError(err instanceof Error ? err.message : "加载失败");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(t);
  }, [toast]);

  const mode: RenderMode =
    modeProp ?? payload?.config?.render_mode ?? "GRADED_READER";

  const badge = useMemo(() => {
    const lex = payload ? averageLexile(payload.chapters) : null;
    return modeBadgeLabel(mode, payload?.config, lex);
  }, [payload, mode]);

  const showToast = useCallback((msg: string) => setToast(msg), []);

  const onSaveParagraph = useCallback(
    async (chapterIndex: number, paragraphIndex: number, text: string) => {
      const res = await api.rewriteParagraph(jobId, {
        chapter_index: chapterIndex,
        paragraph_index: paragraphIndex,
        text,
      });
      setPayload((prev) => {
        if (!prev) return prev;
        const chapters = prev.chapters.map((ch) => {
          if (ch.chapter_index !== chapterIndex) return ch;
          if (res.chapter) return res.chapter;
          const paragraphs = [...ch.paragraphs];
          paragraphs[paragraphIndex] = res.text;
          return { ...ch, paragraphs };
        });
        return { ...prev, chapters };
      });
      showToast(
        res.offline ? "段落已本地保存（rewrite API 不可用）" : "段落已更新",
      );
    },
    [jobId, showToast],
  );

  const onRedraw = useCallback(
    async (args: {
      asset_id?: string;
      page_number: number;
      prompt_override?: string;
    }) => {
      const next = await api.redrawIllustration(jobId, {
        asset_id: args.asset_id,
        page_number: args.page_number,
        prompt_override: args.prompt_override,
      });
      setPayload((prev) => ({
        ...(prev ?? next),
        ...next,
        chapters: next.chapters?.length ? next.chapters : prev?.chapters ?? [],
        illustrations: next.illustrations ?? prev?.illustrations ?? [],
      }));
      setOffline(Boolean(next.offline) || offline);
      showToast(
        next.offline ? "插画已本地重绘（offline stub）" : "插画重绘完成",
      );
    },
    [jobId, offline, showToast],
  );

  const onExportPdf = useCallback(async () => {
    setExporting(true);
    const openPrintFallback = () => {
      window.open(`/print/${jobId}`, "_blank", "noopener,noreferrer");
    };
    try {
      const res = await api.exportPdf(jobId);
      const url = res.pdf_url ?? "";
      const isRealPdf =
        /^https?:\/\//i.test(url) &&
        (url.includes("/books/") || url.endsWith(".pdf")) &&
        !res.offline;
      if (isRealPdf) {
        window.open(url, "_blank", "noopener,noreferrer");
        showToast("PDF 导出已启动");
      } else {
        // Playwright OOM / API down / soft offline → browser print-to-PDF
        openPrintFallback();
        showToast("已打开打印页 — 可用浏览器「存储为 PDF」");
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "导出失败，已打开打印页");
      openPrintFallback();
    } finally {
      setExporting(false);
    }
  }, [jobId, showToast]);

  return (
    <div className="min-h-screen bg-paper-grain text-ink">
      <BookToolbar
        jobId={jobId}
        modeBadge={badge}
        vocabHighlight={vocabHighlight}
        onToggleVocab={() => setVocabHighlight((v) => !v)}
        onExportPdf={() => void onExportPdf()}
        exporting={exporting}
        offline={offline}
      />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {loading ? (
          <div className="flex min-h-[40vh] flex-col items-center justify-center gap-3 text-ink-muted">
            <Loader2 className="h-8 w-8 animate-spin text-moss" />
            <p className="text-sm">加载书本预览…</p>
          </div>
        ) : loadError || !payload ? (
          <div className="surface-card mx-auto max-w-lg p-8 text-center">
            <p className="font-display text-xl text-ink">无法加载预览</p>
            <p className="mt-2 text-sm text-ink-muted">
              {loadError ?? "未知错误"}
            </p>
          </div>
        ) : mode === "PICTURE_BOOK" ? (
          <PictureBookLayout
            jobId={jobId}
            payload={payload}
            vocabHighlight={vocabHighlight}
            onSaveParagraph={onSaveParagraph}
            onRedraw={onRedraw}
          />
        ) : (
          <GradedReaderLayout
            jobId={jobId}
            payload={payload}
            vocabHighlight={vocabHighlight}
            onSaveParagraph={onSaveParagraph}
            onRedraw={onRedraw}
          />
        )}
      </main>

      {toast ? (
        <div
          role="status"
          className="no-print fixed bottom-6 left-1/2 z-40 -translate-x-1/2 rounded-full border border-paper-line bg-paper-raised px-4 py-2 text-sm text-ink shadow-card"
        >
          {toast}
        </div>
      ) : null}
    </div>
  );
}
