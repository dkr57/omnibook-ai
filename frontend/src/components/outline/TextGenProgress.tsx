"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2, CheckCircle2, UserRound } from "lucide-react";
import { api, pollJobStatus } from "@/lib/api";
import type {
  ChapterContent,
  JobEventSchema,
  JobState,
  RenderMode,
} from "@/lib/types";
import { jobProgressPercent, PIPELINE_ORDER } from "@/lib/types";

type TextGenProgressProps = {
  jobId: string;
  initialState: JobState;
  offline?: boolean;
  mode?: RenderMode | null;
};

const TEXT_DONE: JobState[] = [
  "CHARACTER_ANCHOR_GEN",
  "AWAITING_ANCHOR_CONFIRM",
  "ILLUSTRATION_BATCH_GEN",
  "INTERACTIVE_PREVIEW_EDIT",
  "PDF_COMPILATION",
];

export function TextGenProgress({
  jobId,
  initialState,
  offline,
  mode,
}: TextGenProgressProps) {
  const router = useRouter();
  const [state, setState] = useState<JobState>(initialState);
  const [chapters, setChapters] = useState<ChapterContent[]>([]);
  const [events, setEvents] = useState<JobEventSchema[]>([]);
  const [error, setError] = useState<string | null>(null);

  const characterHref = useMemo(() => {
    const qs = new URLSearchParams();
    if (offline) qs.set("offline", "1");
    if (mode) qs.set("mode", mode);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return `/character/${jobId}${suffix}`;
  }, [jobId, offline, mode]);

  useEffect(() => {
    if (offline) {
      setState("TEXT_GENERATION_LOOP");
      const t = window.setTimeout(() => {
        setState("AWAITING_ANCHOR_CONFIRM");
        setChapters([
          {
            chapter_index: 1,
            title: "Demo chapter",
            paragraphs: ["Offline stub — backend not connected."],
            calculated_lexile: 400,
            cefr_match_rate: 0.9,
            annotations: [],
            grammar_notes: [],
            quizzes: [],
            status: "APPROVED",
          },
        ]);
      }, 1800);
      return () => window.clearTimeout(t);
    }

    const ac = new AbortController();
    (async () => {
      try {
        const final = await pollJobStatus(jobId, {
          intervalMs: 1600,
          maxAttempts: 60,
          signal: ac.signal,
          until: (s) =>
            TEXT_DONE.includes(s.state) ||
            (s.state === "TEXT_GENERATION_LOOP" &&
              Boolean(s.chapters?.length) &&
              (s.chapters ?? []).every((c) => c.status === "APPROVED")),
          onTick: async (s) => {
            setState(s.state);
            if (s.chapters?.length) setChapters(s.chapters);
            if (s.events?.length) setEvents(s.events);
            try {
              const [chs, evs] = await Promise.all([
                api.getChapters(jobId).catch(() => null),
                api.getEvents(jobId).catch(() => null),
              ]);
              if (chs) setChapters(chs);
              if (evs) setEvents(evs);
            } catch {
              /* best-effort */
            }
          },
        });
        setState(final.state);
        if (final.chapters?.length) setChapters(final.chapters);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "轮询失败");
      }
    })();

    return () => ac.abort();
  }, [jobId, offline]);

  const done =
    TEXT_DONE.includes(state) ||
    (chapters.length > 0 && chapters.every((c) => c.status === "APPROVED"));
  const pct = jobProgressPercent(state);

  useEffect(() => {
    if (!done) return;
    const t = window.setTimeout(() => {
      router.push(characterHref);
    }, 1200);
    return () => window.clearTimeout(t);
  }, [done, characterHref, router]);

  return (
    <div className="surface-card space-y-5 p-6 sm:p-8">
      <div className="flex items-start gap-3">
        {done ? (
          <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-moss" />
        ) : (
          <Loader2 className="mt-0.5 h-6 w-6 shrink-0 animate-spin text-moss" />
        )}
        <div>
          <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">
            {done ? "正文管线完成" : "正在生成正文"}
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Agents 3–5 · 逐章写作 → 量化质检 → 伴读组件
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

      {chapters.length > 0 ? (
        <ul className="space-y-2">
          {chapters.map((ch) => (
            <li
              key={ch.chapter_index}
              className="flex items-center justify-between rounded-xl bg-paper px-3 py-2 text-sm ring-1 ring-paper-line"
            >
              <span className="font-medium text-ink">
                Ch.{ch.chapter_index} {ch.title}
              </span>
              <span
                className={`rounded-lg px-2 py-0.5 text-[11px] font-semibold ${
                  ch.status === "APPROVED"
                    ? "bg-moss-mist text-moss-deep"
                    : ch.status === "QA_FAILED"
                      ? "bg-[color-mix(in_srgb,var(--lexile-out)_22%,white)] text-ink"
                      : "bg-paper-raised text-ink-muted"
                }`}
              >
                {ch.status}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <ol className="grid gap-1.5 sm:grid-cols-2">
          {PIPELINE_ORDER.slice(3, 6).map((s) => (
            <li
              key={s}
              className={`rounded-lg px-2.5 py-1.5 text-xs ${
                s === state
                  ? "bg-moss text-paper-raised"
                  : "bg-paper text-ink-muted"
              }`}
            >
              {s}
            </li>
          ))}
        </ol>
      )}

      {events.length > 0 ? (
        <div className="max-h-36 overflow-y-auto rounded-xl bg-paper p-3 text-xs text-ink-muted ring-1 ring-paper-line">
          {events.slice(-8).map((ev) => (
            <p key={ev.id} className="border-b border-paper-line/60 py-1 last:border-0">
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
          <Link href={characterHref} className="btn-primary">
            <UserRound className="h-4 w-4" />
            确认主角定妆照
          </Link>
          <p className="w-full text-xs text-ink-muted">
            即将进入定妆照确认（M3 HITL）…
          </p>
        </div>
      ) : null}
    </div>
  );
}
