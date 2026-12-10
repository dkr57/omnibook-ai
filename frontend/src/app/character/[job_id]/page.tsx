"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { CharacterConfirmCard } from "@/components/character/CharacterConfirmCard";
import { IllustrationProgress } from "@/components/character/IllustrationProgress";
import type {
  BookConfig,
  BookOutline,
  JobState,
  RenderMode,
} from "@/lib/types";

type Phase = "loading" | "generating_sheet" | "confirm" | "illustrating" | "done";

function phaseFromState(state: JobState): Phase {
  if (state === "CHARACTER_ANCHOR_GEN") return "generating_sheet";
  if (state === "AWAITING_ANCHOR_CONFIRM") return "confirm";
  if (state === "ILLUSTRATION_BATCH_GEN") return "illustrating";
  if (state === "INTERACTIVE_PREVIEW_EDIT" || state === "PDF_COMPILATION") {
    return "done";
  }
  // Text just finished — treat as sheet generation in flight
  if (
    state === "TEXT_GENERATION_LOOP" ||
    state === "AWAITING_OUTLINE_CONFIRM" ||
    state === "OUTLINE_GENERATION"
  ) {
    return "generating_sheet";
  }
  return "confirm";
}

export default function CharacterPage() {
  const params = useParams<{ job_id: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const jobId = params.job_id;
  const offline = search.get("offline") === "1";
  const mode = (search.get("mode") as RenderMode | null) ?? null;

  const [phase, setPhase] = useState<Phase>("loading");
  const [state, setState] = useState<JobState>(
    offline ? "AWAITING_ANCHOR_CONFIRM" : "CHARACTER_ANCHOR_GEN",
  );
  const [config, setConfig] = useState<BookConfig | null>(null);
  const [outline, setOutline] = useState<BookOutline | null>(null);
  const [anchorPath, setAnchorPath] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [locking, setLocking] = useState(false);
  const [illustStarted, setIllustStarted] = useState(false);

  const hydrate = useCallback(async () => {
    if (offline) {
      setState("AWAITING_ANCHOR_CONFIRM");
      setPhase("confirm");
      setAnchorPath("offline://character_anchor");
      try {
        const raw = sessionStorage.getItem(`omnibook:outline:${jobId}`);
        if (raw) setOutline(JSON.parse(raw) as BookOutline);
      } catch {
        /* ignore */
      }
      return;
    }

    try {
      const status = await api.getJob(jobId);
      setState(status.state);
      setConfig(status.config ?? null);
      setOutline(status.outline ?? null);
      setAnchorPath(status.character_anchor_path ?? null);

      if (
        status.state === "INTERACTIVE_PREVIEW_EDIT" ||
        status.state === "PDF_COMPILATION"
      ) {
        setPhase("done");
        setIllustStarted(true);
        return;
      }
      if (status.state === "ILLUSTRATION_BATCH_GEN") {
        setPhase("illustrating");
        setIllustStarted(true);
        return;
      }
      if (status.state === "AWAITING_ANCHOR_CONFIRM") {
        setPhase("confirm");
        return;
      }

      // CHARACTER_ANCHOR_GEN or earlier — poll until sheet ready
      setPhase("generating_sheet");
      const final = await api.getJob(jobId);
      // Short poll loop for sheet readiness
      let current = final;
      for (let i = 0; i < 40; i++) {
        if (
          current.state === "AWAITING_ANCHOR_CONFIRM" ||
          current.state === "ILLUSTRATION_BATCH_GEN" ||
          current.state === "INTERACTIVE_PREVIEW_EDIT"
        ) {
          break;
        }
        await new Promise((r) => setTimeout(r, 1200));
        current = await api.getJob(jobId);
        setState(current.state);
        if (current.character_anchor_path) {
          setAnchorPath(current.character_anchor_path);
        }
        if (current.config) setConfig(current.config);
        if (current.outline) setOutline(current.outline);
      }
      setState(current.state);
      setAnchorPath(current.character_anchor_path ?? null);
      setPhase(phaseFromState(current.state));
      if (
        current.state === "ILLUSTRATION_BATCH_GEN" ||
        current.state === "INTERACTIVE_PREVIEW_EDIT"
      ) {
        setIllustStarted(true);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "无法拉取定妆照状态，已切换离线占位",
      );
      setPhase("confirm");
      setState("AWAITING_ANCHOR_CONFIRM");
      setAnchorPath(null);
    }
  }, [jobId, offline]);

  useEffect(() => {
    void hydrate();
  }, [hydrate]);

  async function handleRegenerate() {
    setRegenerating(true);
    setError(null);
    try {
      setPhase("generating_sheet");
      const status = await api.regenerateCharacterAnchor(jobId);
      setState(status.state);
      setAnchorPath(status.character_anchor_path ?? null);
      if (status.config) setConfig(status.config);
      if (status.outline) setOutline(status.outline);
      setPhase(
        status.state === "AWAITING_ANCHOR_CONFIRM" ? "confirm" : "generating_sheet",
      );
      if (status.state === "CHARACTER_ANCHOR_GEN") {
        // Brief wait then re-fetch
        for (let i = 0; i < 20; i++) {
          await new Promise((r) => setTimeout(r, 800));
          const next = await api.getJob(jobId).catch(() => null);
          if (!next) break;
          setState(next.state);
          if (next.character_anchor_path) {
            setAnchorPath(next.character_anchor_path);
          }
          if (next.state === "AWAITING_ANCHOR_CONFIRM") {
            setPhase("confirm");
            break;
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "重新生成失败");
      setPhase("confirm");
    } finally {
      setRegenerating(false);
    }
  }

  async function handleLock() {
    setLocking(true);
    setError(null);
    setPhase("illustrating");
    setIllustStarted(true);
    setState("ILLUSTRATION_BATCH_GEN");
    try {
      const status = await api.lockCharacterAnchor(jobId);
      setState(status.state);
      if (
        status.state === "INTERACTIVE_PREVIEW_EDIT" ||
        status.state === "PDF_COMPILATION"
      ) {
        setPhase("done");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "锁定失败");
      // Keep illustrating UI; progress panel soft-fails to preview
    } finally {
      setLocking(false);
    }
  }

  const showConfirm = phase === "confirm";
  const showIllust =
    phase === "illustrating" || phase === "done" || illustStarted;

  return (
    <div className="relative min-h-dvh overflow-hidden bg-paper-grain">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-72 bg-[radial-gradient(ellipse_at_top,_rgba(58,90,64,0.14),_transparent_60%)]"
      />

      <header className="relative mx-auto flex max-w-3xl items-center justify-between px-6 pb-2 pt-8">
        <div className="flex items-baseline gap-3">
          <Link
            href="/"
            className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
          >
            OmniBook
          </Link>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">
            AI
          </span>
        </div>
        <button
          type="button"
          onClick={() => {
            const qs = new URLSearchParams();
            if (offline) qs.set("offline", "1");
            if (mode) qs.set("mode", mode);
            const suffix = qs.toString() ? `?${qs.toString()}` : "";
            router.push(`/outline/${jobId}${suffix}`);
          }}
          className="inline-flex items-center gap-1.5 text-sm text-ink-muted hover:text-moss"
        >
          <ArrowLeft className="h-4 w-4" />
          返回大纲
        </button>
      </header>

      <main className="relative mx-auto max-w-3xl px-6 pb-16 pt-6">
        <header className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-moss">
            Character · Human-in-the-loop
          </p>
          <h1 className="mt-2 font-display text-3xl font-semibold text-ink sm:text-4xl">
            定妆照锚定
          </h1>
          <p className="mt-2 max-w-lg text-sm text-ink-muted">
            正文已定稿。请确认主角参考图，再启动全书插画批处理。
          </p>
          <p className="mt-1 font-mono text-[11px] text-ink-muted">
            job · {jobId}
            {offline ? " · offline" : null}
            {" · "}
            {state}
          </p>
        </header>

        {phase === "loading" || phase === "generating_sheet" ? (
          <div className="surface-card flex items-center gap-3 p-8 text-sm text-ink-muted animate-fade-up">
            <Loader2 className="h-5 w-5 animate-spin text-moss" />
            {phase === "loading"
              ? "加载定妆照状态…"
              : "Agent 6 正在生成主角定妆照…"}
          </div>
        ) : null}

        {error ? (
          <p className="mb-4 rounded-xl bg-[color-mix(in_srgb,var(--lexile-out)_18%,white)] px-3 py-2 text-sm text-ink">
            {error}
          </p>
        ) : null}

        {showConfirm && !showIllust ? (
          <CharacterConfirmCard
            jobId={jobId}
            characterAnchorPath={anchorPath}
            config={config}
            outline={outline}
            offline={offline || !anchorPath}
            regenerating={regenerating}
            locking={locking}
            onRegenerate={handleRegenerate}
            onLock={handleLock}
          />
        ) : null}

        {showIllust ? (
          <IllustrationProgress
            jobId={jobId}
            initialState={
              phase === "done" ? "INTERACTIVE_PREVIEW_EDIT" : "ILLUSTRATION_BATCH_GEN"
            }
            offline={offline}
            mode={mode}
            started={illustStarted}
          />
        ) : null}
      </main>
    </div>
  );
}
