"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, Check, Loader2, RefreshCw, Save } from "lucide-react";
import { api } from "@/lib/api";
import { buildMockOutline } from "@/lib/mock-outline";
import { OutlineEditor } from "@/components/outline/OutlineEditor";
import { TextGenProgress } from "@/components/outline/TextGenProgress";
import type {
  BookOutline,
  JobState,
  OnboardingAnswers,
  RenderMode,
} from "@/lib/types";

const CHARACTER_PHASE: JobState[] = [
  "CHARACTER_ANCHOR_GEN",
  "AWAITING_ANCHOR_CONFIRM",
  "ILLUSTRATION_BATCH_GEN",
  "INTERACTIVE_PREVIEW_EDIT",
  "PDF_COMPILATION",
];

export default function OutlinePage() {
  const params = useParams<{ job_id: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const jobId = params.job_id;
  const offline = search.get("offline") === "1";
  const mode = (search.get("mode") as RenderMode | null) ?? null;

  const [state, setState] = useState<JobState>(
    offline ? "AWAITING_OUTLINE_CONFIRM" : "OUTLINE_GENERATION",
  );
  const [outline, setOutline] = useState<BookOutline | null>(null);
  const [dirty, setDirty] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [textPhase, setTextPhase] = useState(false);

  const loadOutline = useCallback(async () => {
    setLoading(true);
    setError(null);

    if (offline) {
      let answers: OnboardingAnswers | null = null;
      try {
        const raw = sessionStorage.getItem(`omnibook:onboarding:${jobId}`);
        if (raw) answers = JSON.parse(raw) as OnboardingAnswers;
      } catch {
        /* ignore */
      }
      const cached = sessionStorage.getItem(`omnibook:outline:${jobId}`);
      setOutline(
        cached
          ? (JSON.parse(cached) as BookOutline)
          : buildMockOutline(answers),
      );
      setState("AWAITING_OUTLINE_CONFIRM");
      setLoading(false);
      return;
    }

    try {
      const status = await api.getJob(jobId);
      setState(status.state);

      if (CHARACTER_PHASE.includes(status.state)) {
        const qs = new URLSearchParams();
        if (mode) qs.set("mode", mode);
        const suffix = qs.toString() ? `?${qs.toString()}` : "";
        router.replace(`/character/${jobId}${suffix}`);
        return;
      }

      if (status.state === "TEXT_GENERATION_LOOP") {
        setTextPhase(true);
        if (status.outline) setOutline(status.outline);
        setLoading(false);
        return;
      }

      if (status.state === "OUTLINE_GENERATION") {
        // Poll briefly until AWAITING_OUTLINE_CONFIRM
        for (let i = 0; i < 12; i++) {
          await new Promise((r) => setTimeout(r, 800));
          const next = await api.getJob(jobId);
          setState(next.state);
          if (next.outline) setOutline(next.outline);
          if (next.state === "AWAITING_OUTLINE_CONFIRM") break;
        }
      } else if (status.outline) {
        setOutline(status.outline);
      }

      if (!status.outline) {
        const cached = sessionStorage.getItem(`omnibook:outline:${jobId}`);
        if (cached) setOutline(JSON.parse(cached) as BookOutline);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "无法拉取任务状态（可稍后重试）",
      );
      const cached = sessionStorage.getItem(`omnibook:outline:${jobId}`);
      if (cached) {
        setOutline(JSON.parse(cached) as BookOutline);
        setState("AWAITING_OUTLINE_CONFIRM");
      } else {
        setOutline(buildMockOutline(null));
        setState("AWAITING_OUTLINE_CONFIRM");
      }
    } finally {
      setLoading(false);
    }
  }, [jobId, offline]);

  useEffect(() => {
    void loadOutline();
  }, [loadOutline]);

  function handleOutlineChange(next: BookOutline) {
    setOutline(next);
    setDirty(true);
  }

  async function saveDraft() {
    if (!outline) return;
    setSaving(true);
    setError(null);
    try {
      // TODO(backend): PUT /api/books/{job_id}/outline — falls back locally in api.updateOutline
      await api.updateOutline(jobId, outline);
      sessionStorage.setItem(`omnibook:outline:${jobId}`, JSON.stringify(outline));
      setDirty(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function confirmOutline() {
    if (!outline) return;
    setConfirming(true);
    setError(null);
    try {
      if (!offline) {
        const status = await api.confirmOutlineWithEdits(jobId, outline);
        setState(status.state);
        setDirty(false);
        setTextPhase(true);
      } else {
        sessionStorage.setItem(
          `omnibook:outline:${jobId}`,
          JSON.stringify(outline),
        );
        setState("TEXT_GENERATION_LOOP");
        setTextPhase(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "确认失败");
    } finally {
      setConfirming(false);
    }
  }

  async function regenerate() {
    if (!outline) return;
    setRegenerating(true);
    setError(null);
    try {
      if (!offline) {
        const status = await api.regenerateOutline(jobId, outline);
        setState(status.state);
        if (status.outline) {
          setOutline(status.outline);
          setDirty(false);
        }
      } else {
        const next = buildMockOutline(null);
        next.book_title = `${outline.book_title} (rev)`;
        setOutline(next);
        setDirty(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "重新生成失败");
    } finally {
      setRegenerating(false);
    }
  }

  const canEdit =
    !textPhase &&
    (state === "AWAITING_OUTLINE_CONFIRM" || offline) &&
    !confirming;

  return (
    <div className="relative min-h-dvh overflow-hidden bg-paper-grain">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-72 bg-[radial-gradient(ellipse_at_top,_rgba(58,90,64,0.14),_transparent_60%)]"
      />

      <header className="relative mx-auto flex max-w-3xl items-center justify-between px-6 pb-2 pt-8">
        <div className="flex items-baseline gap-3">
          <Link href="/" className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
            OmniBook
          </Link>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">
            AI
          </span>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-sm text-ink-muted hover:text-moss"
        >
          <ArrowLeft className="h-4 w-4" />
          返回定制
        </Link>
      </header>

      <main className="relative mx-auto max-w-3xl px-6 pb-16 pt-6">
        <header className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-moss">
            Outline · Human-in-the-loop
          </p>
          <h1 className="mt-2 font-display text-3xl font-semibold text-ink sm:text-4xl">
            大纲确认
          </h1>
          <p className="mt-2 max-w-lg text-sm text-ink-muted">
            可微调书名、章节标题与摘要、以及每章目标词汇。确认后进入正文生成循环（文先图后）。
          </p>
          <p className="mt-1 font-mono text-[11px] text-ink-faint">
            job · {jobId}
            {offline ? " · offline" : null}
            {dirty ? " · 未保存编辑" : null}
          </p>
        </header>

        {loading ? (
          <div className="surface-card flex items-center gap-3 p-8 text-sm text-ink-muted">
            <Loader2 className="h-5 w-5 animate-spin text-moss" />
            加载大纲…
          </div>
        ) : textPhase ? (
          <TextGenProgress
            jobId={jobId}
            initialState={state}
            offline={offline}
            mode={mode}
          />
        ) : outline ? (
          <div className="space-y-4">
            <div className="surface-card p-5 sm:p-7">
              <OutlineEditor
                outline={outline}
                onChange={handleOutlineChange}
                disabled={!canEdit}
              />
            </div>

            {error ? (
              <p className="rounded-xl bg-[color-mix(in_srgb,var(--lexile-out)_18%,white)] px-3 py-2 text-sm text-ink">
                {error}
              </p>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className="btn-primary"
                disabled={!canEdit || confirming}
                onClick={confirmOutline}
              >
                <Check className="h-4 w-4" />
                {confirming ? "确认中…" : "确认大纲 · 开始写正文"}
              </button>
              <button
                type="button"
                className="btn-ghost"
                disabled={!canEdit || saving || !dirty}
                onClick={saveDraft}
              >
                <Save className="h-4 w-4" />
                {saving ? "保存中…" : "保存草稿"}
              </button>
              <button
                type="button"
                className="btn-ghost"
                disabled={!canEdit || regenerating}
                onClick={regenerate}
              >
                <RefreshCw
                  className={`h-4 w-4 ${regenerating ? "animate-spin" : ""}`}
                />
                {regenerating ? "重生成中…" : "重新生成大纲"}
              </button>
            </div>
          </div>
        ) : (
          <div className="surface-card p-6 text-sm text-ink-muted">
            未找到大纲。请返回向导重新提交，或确认后端已进入{" "}
            <code className="rounded bg-paper px-1">AWAITING_OUTLINE_CONFIRM</code>。
          </div>
        )}
      </main>
    </div>
  );
}
