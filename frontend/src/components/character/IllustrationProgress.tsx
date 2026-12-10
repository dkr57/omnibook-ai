"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  CheckCircle2,
  ImageIcon,
  Loader2,
} from "lucide-react";
import { api, pollJobStatus } from "@/lib/api";
import type {
  IllustrationAsset,
  JobEventSchema,
  JobState,
  RenderMode,
} from "@/lib/types";
import { jobProgressPercent } from "@/lib/types";

type IllustrationProgressProps = {
  jobId: string;
  initialState?: JobState;
  offline?: boolean;
  mode?: RenderMode | null;
  /** When true, parent already kicked lock / generate — just poll. */
  started?: boolean;
};

const DONE: JobState[] = ["INTERACTIVE_PREVIEW_EDIT", "PDF_COMPILATION"];

export function IllustrationProgress({
  jobId,
  initialState = "ILLUSTRATION_BATCH_GEN",
  offline,
  mode,
  started = true,
}: IllustrationProgressProps) {
  const [state, setState] = useState<JobState>(initialState);
  const [illustrations, setIllustrations] = useState<IllustrationAsset[]>([]);
  const [events, setEvents] = useState<JobEventSchema[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!started) return;

    if (offline) {
      setState("ILLUSTRATION_BATCH_GEN");
      const t1 = window.setTimeout(() => {
        setIllustrations([
          {
            asset_id: "demo-1",
            chapter_index: 1,
            page_number: 1,
            prompt_used: "Offline demo illustration",
            image_local_path: "",
            vision_qa_passed: true,
            vision_qa_feedback: "mock ok",
          },
          {
            asset_id: "demo-2",
            chapter_index: 2,
            page_number: 3,
            prompt_used: "Offline demo illustration 2",
            image_local_path: "",
            vision_qa_passed: true,
            vision_qa_feedback: "mock ok",
          },
        ]);
      }, 900);
      const t2 = window.setTimeout(() => {
        setState("INTERACTIVE_PREVIEW_EDIT");
      }, 2200);
      return () => {
        window.clearTimeout(t1);
        window.clearTimeout(t2);
      };
    }

    const ac = new AbortController();
    (async () => {
      try {
        const final = await pollJobStatus(jobId, {
          intervalMs: 1400,
          maxAttempts: 90,
          signal: ac.signal,
          until: (s) => DONE.includes(s.state),
          onTick: async (s) => {
            setState(s.state);
            if (s.events?.length) setEvents(s.events);
            try {
              const snap = await api.getIllustrationStatus(jobId);
              if (snap.illustrations.length) setIllustrations(snap.illustrations);
              if (snap.events.length) setEvents(snap.events);
            } catch {
              /* best-effort */
            }
          },
        });
        setState(final.state);
        const snap = await api.getIllustrationStatus(jobId).catch(() => null);
        if (snap?.illustrations.length) setIllustrations(snap.illustrations);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "插画进度轮询失败");
        // Soft-fail into preview so demos aren't stuck
        setState("INTERACTIVE_PREVIEW_EDIT");
      }
    })();

    return () => ac.abort();
  }, [jobId, offline, started]);

  const done = DONE.includes(state);
  const pct = Math.max(jobProgressPercent(state), done ? 100 : 55);

  return (
    <div className="surface-card space-y-5 p-6 sm:p-8 animate-fade-up">
      <div className="flex items-start gap-3">
        {done ? (
          <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-moss" />
        ) : (
          <Loader2 className="mt-0.5 h-6 w-6 shrink-0 animate-spin text-moss" />
        )}
        <div>
          <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">
            {done ? "插画批处理完成" : "正在生成插画"}
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Agent 6 · 分镜提示词 → 参考图锚定生图 → Vision QA
            {offline ? " · 离线演示" : null}
          </p>
        </div>
      </div>

      <div>
        <div className="mb-1.5 flex justify-between text-xs font-semibold uppercase tracking-wider text-ink-muted">
          <span>{state}</span>
          <span>{pct}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-paper ring-1 ring-paper-line">
          <div
            className="h-full rounded-full bg-moss transition-all duration-500"
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {illustrations.length > 0 ? (
        <ul className="grid gap-2 sm:grid-cols-2">
          {illustrations.map((asset) => (
            <li
              key={asset.asset_id}
              className="flex items-center gap-3 rounded-xl bg-paper px-3 py-2.5 text-sm ring-1 ring-paper-line"
            >
              <ImageIcon className="h-4 w-4 shrink-0 text-moss" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-ink">
                  Ch.{asset.chapter_index} · p.{asset.page_number}
                </p>
                <p className="truncate text-[11px] text-ink-muted">
                  {asset.vision_qa_passed ? "Vision QA ✓" : "Vision QA · retry"}
                </p>
              </div>
            </li>
          ))}
        </ul>
      ) : !done ? (
        <p className="rounded-xl bg-paper px-3 py-3 text-sm text-ink-muted ring-1 ring-paper-line">
          正在排队云端生图（限速队列）…
        </p>
      ) : null}

      {events.length > 0 ? (
        <div className="max-h-36 overflow-y-auto rounded-xl bg-paper p-3 text-xs text-ink-muted ring-1 ring-paper-line">
          {events.slice(-8).map((ev) => (
            <p
              key={ev.id}
              className="border-b border-paper-line/60 py-1 last:border-0"
            >
              <span className="font-medium text-ink-soft">{ev.event_type}</span>
              {" · "}
              {ev.message}
            </p>
          ))}
        </div>
      ) : null}

      {error ? (
        <p className="rounded-xl bg-[color-mix(in_srgb,var(--lexile-out)_18%,white)] px-3 py-2 text-sm text-ink">
          {error}
        </p>
      ) : null}

      {done ? (
        <div className="flex flex-wrap gap-2 border-t border-paper-line pt-5">
          <Link
            href={`/book/${jobId}${mode ? `?mode=${mode}` : ""}`}
            className="btn-primary"
          >
            <BookOpen className="h-4 w-4" />
            打开书籍预览
          </Link>
          <p className="w-full text-xs text-ink-muted">
            双模式排版与局部重绘将在 M4 完善；当前为预览壳 + 重绘按钮占位。
          </p>
        </div>
      ) : null}
    </div>
  );
}
