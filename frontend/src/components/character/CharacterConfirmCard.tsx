"use client";

import { useState } from "react";
import { Lock, RefreshCw, Sparkles, UserRound } from "lucide-react";
import {
  mockCharacterSheetDataUrl,
  resolveAssetUrl,
} from "@/lib/api";
import type { BookConfig, BookOutline } from "@/lib/types";

type CharacterConfirmCardProps = {
  jobId: string;
  characterAnchorPath?: string | null;
  config?: BookConfig | null;
  outline?: BookOutline | null;
  offline?: boolean;
  regenerating?: boolean;
  locking?: boolean;
  onRegenerate: () => void;
  onLock: () => void;
};

export function CharacterConfirmCard({
  jobId,
  characterAnchorPath,
  config,
  outline,
  offline,
  regenerating,
  locking,
  onRegenerate,
  onLock,
}: CharacterConfirmCardProps) {
  const [imgFailed, setImgFailed] = useState(false);
  const rev =
    typeof window !== "undefined"
      ? sessionStorage.getItem(`omnibook:anchor-rev:${jobId}`)
      : null;

  const remoteUrl = resolveAssetUrl(characterAnchorPath, jobId);
  const sheetSrc =
    offline || imgFailed || !remoteUrl
      ? mockCharacterSheetDataUrl(rev ?? jobId)
      : remoteUrl;

  const profile =
    config?.character_profile ||
    outline?.character_sheet_prompt ||
    "主角定妆照（参考图锁定后用于全书插画一致性）";

  return (
    <div className="surface-card overflow-hidden animate-fade-up">
      <div className="border-b border-paper-line bg-moss-mist/40 px-5 py-4 sm:px-7">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-moss">
          Character Anchor · HITL
        </p>
        <h2 className="mt-1 font-display text-xl font-semibold text-ink sm:text-2xl">
          主角定妆照确认
        </h2>
        <p className="mt-1 max-w-xl text-sm text-ink-muted">
          锁定后，后续所有内页插画将强制以本参考图为视觉锚点（SPEC 跨页角色一致性）。
          {offline ? " · 离线演示占位图" : null}
        </p>
      </div>

      <div className="grid gap-6 p-5 sm:p-7 lg:grid-cols-[1.35fr_1fr]">
        <div className="relative overflow-hidden rounded-2xl bg-paper ring-1 ring-paper-line">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            key={sheetSrc}
            src={sheetSrc}
            alt="Character reference sheet"
            className="aspect-[16/9] w-full object-cover"
            onError={() => setImgFailed(true)}
          />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink/55 to-transparent px-4 pb-3 pt-10">
            <p className="text-xs font-medium text-paper-raised">
              Front · ¾ · Profile
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <div className="rounded-xl bg-paper px-4 py-3 ring-1 ring-paper-line">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-moss">
              <UserRound className="h-3.5 w-3.5" />
              角色设定
            </div>
            <p className="mt-2 text-sm leading-relaxed text-ink-soft">{profile}</p>
            {config?.art_style ? (
              <p className="mt-2 text-xs text-ink-muted">
                画风 · {config.art_style}
              </p>
            ) : null}
            {outline?.book_title ? (
              <p className="mt-1 text-xs text-ink-muted">
                书名 · {outline.book_title}
              </p>
            ) : null}
          </div>

          <div className="rounded-xl bg-paper px-4 py-3 text-xs leading-relaxed text-ink-muted ring-1 ring-paper-line">
            <p className="flex items-start gap-2">
              <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-moss" />
              不满意可重新生成定妆照；满意后锁定形象，才会进入插画批处理（文先图后）。
            </p>
          </div>

          <div className="mt-auto flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <button
              type="button"
              className="btn-primary"
              disabled={locking || regenerating}
              onClick={onLock}
            >
              <Lock className="h-4 w-4" />
              {locking ? "锁定中…" : "锁定主角形象 · 开始插画"}
            </button>
            <button
              type="button"
              className="btn-ghost"
              disabled={locking || regenerating}
              onClick={onRegenerate}
            >
              <RefreshCw
                className={`h-4 w-4 ${regenerating ? "animate-spin" : ""}`}
              />
              {regenerating ? "重新生成中…" : "重新生成定妆照"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
