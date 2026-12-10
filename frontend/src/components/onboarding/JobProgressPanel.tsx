"use client";

import Link from "next/link";
import {
  CheckCircle2,
  Loader2,
  Printer,
  BookOpen,
  ListTree,
} from "lucide-react";
import type { JobState, RenderMode } from "@/lib/types";
import { jobProgressPercent, PIPELINE_ORDER } from "@/lib/types";

type JobProgressPanelProps = {
  jobId: string;
  state: JobState;
  offline?: boolean;
  mode?: RenderMode | null;
  error?: string | null;
  primaryHref?: string;
  primaryLabel?: string;
};

export function JobProgressPanel({
  jobId,
  state,
  offline,
  mode,
  error,
  primaryHref,
  primaryLabel,
}: JobProgressPanelProps) {
  const pct = jobProgressPercent(state);
  const waitingOutline = state === "AWAITING_OUTLINE_CONFIRM";
  const waiting =
    waitingOutline ||
    state === "AWAITING_ANCHOR_CONFIRM" ||
    state === "INTERACTIVE_PREVIEW_EDIT";

  const outlineQs = new URLSearchParams();
  if (mode) outlineQs.set("mode", mode);
  if (offline) outlineQs.set("offline", "1");
  const outlineSuffix = outlineQs.toString() ? `?${outlineQs.toString()}` : "";
  const outlineHref = primaryHref ?? `/outline/${jobId}${outlineSuffix}`;

  return (
    <div className="surface-card space-y-5 p-6 sm:p-8">
      <div className="flex items-start gap-3">
        {waiting ? (
          <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-moss" />
        ) : (
          <Loader2 className="mt-0.5 h-6 w-6 shrink-0 animate-spin text-moss" />
        )}
        <div>
          <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">
            {waitingOutline
              ? "大纲已就绪"
              : waiting
                ? "任务已创建"
                : "管线运行中"}
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            job_id ·{" "}
            <code className="rounded bg-paper px-1.5 py-0.5">{jobId}</code>
            {offline ? " · 本地离线占位（后端未连通）" : null}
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

      <ol className="grid gap-1.5 sm:grid-cols-2">
        {PIPELINE_ORDER.map((s) => {
          const done =
            PIPELINE_ORDER.indexOf(s) <= PIPELINE_ORDER.indexOf(state);
          return (
            <li
              key={s}
              className={`rounded-lg px-2.5 py-1.5 text-xs ${
                s === state
                  ? "bg-moss text-paper-raised"
                  : done
                    ? "bg-moss-mist text-moss-deep"
                    : "bg-paper text-ink-muted"
              }`}
            >
              {s}
            </li>
          );
        })}
      </ol>

      {error ? (
        <p className="rounded-xl bg-[color-mix(in_srgb,var(--lexile-out)_18%,white)] px-3 py-2 text-sm text-ink">
          {error}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2 border-t border-paper-line pt-5">
        <Link href={outlineHref} className="btn-primary">
          <ListTree className="h-4 w-4" />
          {primaryLabel ?? "确认大纲"}
        </Link>
        <Link
          href={`/book/${jobId}${mode ? `?mode=${mode}` : ""}`}
          className="btn-ghost"
        >
          <BookOpen className="h-4 w-4" />
          打开预览
        </Link>
        <Link href={`/print/${jobId}`} className="btn-ghost">
          <Printer className="h-4 w-4" />
          打印布局
        </Link>
      </div>
    </div>
  );
}
