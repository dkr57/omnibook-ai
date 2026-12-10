"use client";

import { useState } from "react";
import { ImageIcon, Loader2, RefreshCw, X } from "lucide-react";
import type { IllustrationAsset } from "@/lib/types";
import { resolveAssetUrl } from "@/lib/api";

export type RedrawImageButtonProps = {
  jobId: string;
  asset?: IllustrationAsset | null;
  /** Fallback page number when asset is missing (creates offline stub). */
  pageNumber: number;
  imageSrc: string | null;
  alt: string;
  className?: string;
  imageClassName?: string;
  onRedraw: (args: {
    asset_id?: string;
    page_number: number;
    prompt_override?: string;
  }) => Promise<void>;
};

/**
 * Hover overlay 「重绘此图」→ optional prompt tweak → redraw API.
 */
export function RedrawableImage({
  jobId,
  asset,
  pageNumber,
  imageSrc,
  alt,
  className = "",
  imageClassName = "",
  onRedraw,
}: RedrawImageButtonProps) {
  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState(asset?.prompt_used ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const resolved =
    imageSrc ??
    (asset
      ? resolveAssetUrl(asset.image_local_path, jobId, `page-${pageNumber}.png`)
      : null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await onRedraw({
        asset_id: asset?.asset_id,
        page_number: asset?.page_number ?? pageNumber,
        prompt_override: prompt.trim() || undefined,
      });
      setOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "重绘失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={`group relative overflow-hidden ${className}`}>
      {resolved ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={resolved}
          alt={alt}
          className={`h-full w-full object-cover ${imageClassName}`}
        />
      ) : (
        <div
          className={`flex h-full min-h-[200px] w-full flex-col items-center justify-center gap-2 bg-moss-mist/70 text-moss ${imageClassName}`}
        >
          <ImageIcon className="h-10 w-10 opacity-50" aria-hidden />
          <span className="text-sm">插画占位</span>
        </div>
      )}

      <div className="absolute right-3 top-3 opacity-100 transition sm:opacity-0 sm:group-hover:opacity-100">
        <button
          type="button"
          onClick={() => {
            setPrompt(asset?.prompt_used ?? "");
            setError(null);
            setOpen(true);
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-paper-line bg-paper-raised/95 px-2.5 py-1.5 text-[11px] font-medium text-ink shadow-sm backdrop-blur-sm transition hover:border-moss/40 hover:text-moss"
        >
          <RefreshCw className="h-3 w-3" />
          重绘此图
        </button>
      </div>

      {open ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="redraw-title"
          onClick={() => !busy && setOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-2xl border border-paper-line bg-paper-raised p-5 shadow-card"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3
                  id="redraw-title"
                  className="font-display text-lg text-ink"
                >
                  重绘此图
                </h3>
                <p className="mt-1 text-xs text-ink-muted">
                  仅更新本页插画，主角定妆照与其他页面保持不变。
                </p>
              </div>
              <button
                type="button"
                className="rounded-lg p-1 text-ink-muted hover:bg-paper hover:text-ink"
                disabled={busy}
                onClick={() => setOpen(false)}
                aria-label="关闭"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <label className="mt-4 block text-xs font-medium text-ink-soft">
              提示词微调（可选）
              <textarea
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                rows={4}
                disabled={busy}
                placeholder="例如：soft moonlight, cream scarf more visible…"
                className="mt-1.5 w-full resize-y rounded-xl border border-paper-line bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-moss/40 focus:ring-2 focus:ring-moss/15"
              />
            </label>

            {error ? (
              <p className="mt-2 text-xs text-amber-700">{error}</p>
            ) : null}

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                className="btn-ghost !py-2 text-sm"
                disabled={busy}
                onClick={() => setOpen(false)}
              >
                取消
              </button>
              <button
                type="button"
                className="btn-primary !py-2 text-sm"
                disabled={busy}
                onClick={() => void submit()}
              >
                {busy ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <RefreshCw className="h-4 w-4" />
                )}
                开始重绘
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
