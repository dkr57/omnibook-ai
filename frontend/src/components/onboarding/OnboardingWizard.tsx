"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  GraduationCap,
  Loader2,
  Sparkles,
} from "lucide-react";
import { ApiWakeBanner } from "@/components/ApiWakeBanner";
import { api, pollJobStatus } from "@/lib/api";
import { audienceLabel, renderModeLabel } from "@/lib/mode-labels";
import {
  BLIND_SENTENCES,
  CEFR_HINT_CARDS,
  EXAM_GOALS,
  GRADED_ART_STYLES,
  PAGE_OPTIONS_GRADED,
  PAGE_OPTIONS_PICTURE,
  PICTURE_ART_STYLES,
  TOPIC_PRESETS,
} from "@/lib/onboarding-options";
import {
  draftToOnboardingAnswers,
  type JobState,
  type OnboardingBranch,
  type OnboardingDraft,
  type TargetAudience,
} from "@/lib/types";
import { useBackendWake } from "@/lib/useBackendWake";
import { DemoBookShortcuts } from "./DemoBookShortcuts";
import { JobProgressPanel } from "./JobProgressPanel";

/**
 * Dynamic step ids — branch A (picture) vs B (exam) diverge after audience.
 * Spec §5.1:
 *   A: age → Lexile/blind → character → art style → pages
 *   B: goal → CEFR/Lexile hints → topic → style → pages
 */
type StepId =
  | "audience"
  | "age"
  | "level"
  | "goal"
  | "proficiency"
  | "topic"
  | "character"
  | "art_style"
  | "pages"
  | "review";

const initialDraft: OnboardingDraft = {
  branch: null,
  target_audience: null,
  proficiency_system: null,
  proficiency_value: "",
  learning_goal: "",
  character_profile: "",
  art_style: "",
  target_pages: 8,
  lexile_mode: "known",
};

function stepsForBranch(branch: OnboardingBranch | null): {
  id: StepId;
  label: string;
}[] {
  if (branch === "picture_book") {
    return [
      { id: "audience", label: "读者" },
      { id: "age", label: "年龄" },
      { id: "level", label: "水平" },
      { id: "character", label: "主角" },
      { id: "art_style", label: "画风" },
      { id: "pages", label: "页数" },
      { id: "review", label: "确认" },
    ];
  }
  if (branch === "graded_reader") {
    return [
      { id: "audience", label: "读者" },
      { id: "goal", label: "目标" },
      { id: "proficiency", label: "水平" },
      { id: "topic", label: "题材" },
      { id: "art_style", label: "风格" },
      { id: "pages", label: "页数" },
      { id: "review", label: "确认" },
    ];
  }
  return [{ id: "audience", label: "读者" }];
}

export function OnboardingWizard() {
  const router = useRouter();
  const wake = useBackendWake();
  const [step, setStep] = useState<StepId>("audience");
  const [draft, setDraft] = useState<OnboardingDraft>(initialDraft);
  const [submitting, setSubmitting] = useState(false);
  const [handoff, setHandoff] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobState, setJobState] = useState<JobState | null>(null);
  const [offline, setOffline] = useState(false);

  const steps = useMemo(() => stepsForBranch(draft.branch), [draft.branch]);
  const stepIndex = Math.max(0, steps.findIndex((s) => s.id === step));
  const isFirstStep = stepIndex <= 0;

  const canContinue = useMemo(() => {
    switch (step) {
      case "audience":
        return draft.branch !== null && draft.target_audience !== null;
      case "age":
        return Boolean((draft.age_or_grade ?? "").trim());
      case "level": {
        if (draft.lexile_mode === "blind") {
          return Boolean(draft.blind_passage_id && draft.proficiency_value);
        }
        return Boolean(draft.proficiency_value.trim());
      }
      case "goal":
        return Boolean(draft.learning_goal.trim());
      case "proficiency":
        return Boolean(draft.proficiency_value.trim());
      case "topic":
        return Boolean(draft.genre_preference);
      case "character":
        return Boolean(draft.character_profile.trim());
      case "art_style":
        if (draft.branch === "graded_reader") {
          return (
            Boolean(draft.art_style) && Boolean(draft.character_profile.trim())
          );
        }
        return Boolean(draft.art_style);
      case "pages":
        return draft.target_pages >= 4;
      case "review":
        return true;
      default:
        return false;
    }
  }, [step, draft]);

  function selectBranch(branch: OnboardingBranch, audience: TargetAudience) {
    setDraft((d) => ({
      ...d,
      branch,
      target_audience: audience,
      proficiency_system: branch === "picture_book" ? "LEXILE" : "CEFR",
      proficiency_value: "",
      art_style: "",
      learning_goal: "",
      character_profile: "",
      target_pages: branch === "picture_book" ? 12 : 12,
      genre_preference: undefined,
      blind_passage_id: undefined,
      lexile_mode: "known",
      age_or_grade: undefined,
    }));
    setStep("audience");
  }

  function goNext() {
    const next = steps[stepIndex + 1];
    if (next) setStep(next.id);
  }

  function goBack() {
    const prev = steps[stepIndex - 1];
    if (prev) setStep(prev.id);
  }

  async function handleSubmit() {
    setSubmitting(true);
    setSubmitError(null);
    try {
      // Ensure Branch A has a learning_goal even if only age was collected
      const filled: OnboardingDraft = {
        ...draft,
        learning_goal:
          draft.learning_goal.trim() ||
          (draft.branch === "picture_book"
            ? "亲子共读 · 睡前勇气培养"
            : draft.learning_goal),
      };
      const answers = draftToOnboardingAnswers(filled);
      const result = await api.createBookFromOnboarding(answers);
      setJobId(result.job_id);
      setJobState(result.state as JobState);
      setOffline(Boolean(result.offline));
      setHandoff(true);

      const mode =
        draft.branch === "picture_book" ? "PICTURE_BOOK" : "GRADED_READER";
      const qs = new URLSearchParams();
      qs.set("mode", mode);
      if (result.offline) qs.set("offline", "1");

      if (result.offline) {
        router.push(`/outline/${result.job_id}?${qs.toString()}`);
        return;
      }

      // Poll until outline is ready for HITL, then navigate
      try {
        const polled = await pollJobStatus(result.job_id, {
          intervalMs: 1200,
          maxAttempts: 20,
          until: (s) =>
            s.state === "AWAITING_OUTLINE_CONFIRM" ||
            s.state === "TEXT_GENERATION_LOOP",
          onTick: (s) => setJobState(s.state),
        });
        setJobState(polled.state);
        router.push(`/outline/${result.job_id}?${qs.toString()}`);
      } catch {
        // Still hand off to outline page — it will poll / show offline fallback
        router.push(`/outline/${result.job_id}?${qs.toString()}`);
      }
    } catch (err) {
      setHandoff(false);
      setSubmitError(
        err instanceof Error ? err.message : "提交失败，请稍后重试",
      );
    } finally {
      setSubmitting(false);
    }
  }

  const styles =
    draft.branch === "graded_reader" ? GRADED_ART_STYLES : PICTURE_ART_STYLES;
  const pageOptions =
    draft.branch === "graded_reader"
      ? PAGE_OPTIONS_GRADED
      : PAGE_OPTIONS_PICTURE;

  // Brief in-place progress while waiting to navigate
  if (jobId && jobState && (submitting || handoff)) {
    return (
      <Shell wake={wake}>
        <JobProgressPanel
          jobId={jobId}
          state={jobState}
          offline={offline}
          mode={
            draft.branch === "picture_book" ? "PICTURE_BOOK" : "GRADED_READER"
          }
          error={submitError}
        />
      </Shell>
    );
  }

  return (
    <Shell wake={wake}>
      <div className="mb-8 max-w-2xl animate-fade-up">
        <p className="font-display text-2xl font-medium leading-snug text-ink text-balance sm:text-3xl">
          告诉我读者是谁，我们生成一本刚好合适的书。
        </p>
        <p className="mt-3 text-sm leading-relaxed text-ink-muted">
          分步卡片问答 · 幼龄绘本与学术精读双路由隔离
        </p>
        <DemoBookShortcuts />
      </div>

      {/* list-none prevents browser &lt;ol&gt; markers doubling our manual index */}
      <ol className="mb-8 flex list-none flex-wrap gap-2 p-0">
        {steps.map((s, i) => {
          const active = s.id === step;
          const done = i < stepIndex;
          return (
            <li
              key={s.id}
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold tracking-wide transition ${
                active
                  ? "bg-moss text-paper-raised"
                  : done
                    ? "bg-moss-mist text-moss-deep"
                    : "bg-paper-raised/80 text-ink-muted ring-1 ring-paper-line"
              }`}
            >
              <span
                className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] ${
                  active
                    ? "bg-paper-raised/25"
                    : "bg-paper-raised/90 text-ink-muted"
                }`}
                aria-hidden
              >
                {i + 1}
              </span>
              {s.label}
            </li>
          );
        })}
      </ol>

      <section className="surface-card animate-fade-up p-6 sm:p-8">
        {step === "audience" && (
          <div className="space-y-5">
            <StepHeading
              title="这本阅读本给谁看？"
              subtitle="选择后将进入对应的问题分支与排版模板。"
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <BranchCard
                selected={draft.branch === "picture_book"}
                icon={<BookOpen className="h-5 w-5" />}
                title="幼龄儿童 / 小学低年级"
                description="沉浸全幅绘本版 · 大图跨页、亲子互动、严格控词"
                onClick={() => selectBranch("picture_book", "preschool")}
              />
              <BranchCard
                selected={draft.branch === "graded_reader"}
                icon={<GraduationCap className="h-5 w-5" />}
                title="初高中 / 四六级 / 雅思"
                description="学术双栏精读版 · 侧栏生词、语法拆解、章节自测"
                onClick={() => selectBranch("graded_reader", "high_school")}
              />
            </div>

            {draft.branch === "picture_book" && (
              <AudienceChips
                label="细分层级"
                options={[
                  { value: "preschool", label: "幼龄学前" },
                  { value: "primary", label: "小学低年级" },
                ]}
                value={draft.target_audience}
                onChange={(v) =>
                  setDraft((d) => ({
                    ...d,
                    target_audience: v as TargetAudience,
                  }))
                }
              />
            )}

            {draft.branch === "graded_reader" && (
              <AudienceChips
                label="细分层级"
                options={[
                  { value: "high_school", label: "初高中" },
                  { value: "university_exam", label: "四六级 / 雅思留学" },
                ]}
                value={draft.target_audience}
                onChange={(v) =>
                  setDraft((d) => ({
                    ...d,
                    target_audience: v as TargetAudience,
                  }))
                }
              />
            )}
          </div>
        )}

        {/* ── Branch A: age ── */}
        {step === "age" && (
          <div className="space-y-5">
            <StepHeading
              title="孩子多大了？"
              subtitle="年龄 / 年级会写入学习目标上下文，帮助控词与页量。"
            />
            <Field
              label="孩子年龄 / 年级"
              value={draft.age_or_grade ?? ""}
              onChange={(v) => setDraft((d) => ({ ...d, age_or_grade: v }))}
              placeholder="例如：6 岁 · 一年级"
            />
            <Field
              label="成长目标（可选）"
              value={draft.learning_goal}
              onChange={(v) => setDraft((d) => ({ ...d, learning_goal: v }))}
              placeholder="例如：睡前勇气培养、亲子共读习惯"
            />
          </div>
        )}

        {/* ── Branch A: Lexile or blind ── */}
        {step === "level" && (
          <div className="space-y-5">
            <StepHeading
              title="当前阅读水平"
              subtitle="可直接填蓝思值，或点选「不知道」用三段短句盲测。"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  setDraft((d) => ({
                    ...d,
                    lexile_mode: "known",
                    blind_passage_id: undefined,
                    proficiency_system: "LEXILE",
                  }))
                }
                className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
                  draft.lexile_mode !== "blind"
                    ? "bg-moss text-paper-raised"
                    : "bg-paper ring-1 ring-paper-line text-ink-soft"
                }`}
              >
                我知道蓝思值
              </button>
              <button
                type="button"
                onClick={() =>
                  setDraft((d) => ({
                    ...d,
                    lexile_mode: "blind",
                    proficiency_value: "",
                    proficiency_system: "LEXILE",
                  }))
                }
                className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
                  draft.lexile_mode === "blind"
                    ? "bg-moss text-paper-raised"
                    : "bg-paper ring-1 ring-paper-line text-ink-soft"
                }`}
              >
                不知道 → 盲测短句
              </button>
            </div>

            {draft.lexile_mode === "blind" ? (
              <div className="space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  请选择孩子「刚好读起来轻松」的一段
                </p>
                {BLIND_SENTENCES.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() =>
                      setDraft((d) => ({
                        ...d,
                        blind_passage_id: s.id,
                        proficiency_system: "LEXILE",
                        proficiency_value: s.lexile,
                      }))
                    }
                    className={`w-full rounded-2xl border px-4 py-3 text-left transition ${
                      draft.blind_passage_id === s.id
                        ? "border-moss bg-moss-mist/60"
                        : "border-paper-line bg-paper hover:border-ink-muted/35"
                    }`}
                  >
                    <span className="font-reading text-sm leading-relaxed text-ink">
                      {s.text}
                    </span>
                    <span className="mt-1 block text-[11px] text-ink-muted">
                      估测 · {s.lexile}
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <Field
                label="蓝思值（Lexile）"
                value={draft.proficiency_value}
                onChange={(v) =>
                  setDraft((d) => ({
                    ...d,
                    proficiency_system: "LEXILE",
                    proficiency_value: v,
                  }))
                }
                placeholder="例如：250L"
              />
            )}
          </div>
        )}

        {/* ── Branch B: exam goal ── */}
        {step === "goal" && (
          <div className="space-y-5">
            <StepHeading
              title="备考目标"
              subtitle="选择目标后可继续微调描述文案。"
            />
            <div className="flex flex-wrap gap-2">
              {EXAM_GOALS.map((g) => (
                <button
                  key={g.id}
                  type="button"
                  onClick={() =>
                    setDraft((d) => ({
                      ...d,
                      learning_goal: g.label,
                      target_audience: g.audience,
                    }))
                  }
                  className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
                    draft.learning_goal === g.label
                      ? "bg-moss text-paper-raised"
                      : "bg-paper ring-1 ring-paper-line text-ink-soft hover:ring-ink-muted/30"
                  }`}
                >
                  {g.label}
                </button>
              ))}
            </div>
            <Field
              label="备考 / 学习目标（可改）"
              value={draft.learning_goal}
              onChange={(v) => setDraft((d) => ({ ...d, learning_goal: v }))}
              placeholder="例如：雅思阅读同源训练 · 四级核心词"
            />
          </div>
        )}

        {/* ── Branch B: CEFR / Lexile hints ── */}
        {step === "proficiency" && (
          <div className="space-y-5">
            <StepHeading
              title="当前语言水平"
              subtitle="点选 CEFR 对照卡，或直接填写蓝思值。"
            />
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                CEFR 对照卡（含考试分数提示）
              </p>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {CEFR_HINT_CARDS.map((c) => (
                  <button
                    key={c.level}
                    type="button"
                    onClick={() =>
                      setDraft((d) => ({
                        ...d,
                        proficiency_system: "CEFR",
                        proficiency_value: c.level,
                      }))
                    }
                    className={`rounded-2xl border px-3 py-3 text-left transition ${
                      draft.proficiency_system === "CEFR" &&
                      draft.proficiency_value === c.level
                        ? "border-moss bg-moss-mist/60"
                        : "border-paper-line bg-paper hover:border-ink-muted/35"
                    }`}
                  >
                    <span className="font-display text-lg font-semibold text-ink">
                      {c.title}
                    </span>
                    <span className="mt-1 block text-xs leading-relaxed text-ink-muted">
                      {c.hint}
                    </span>
                  </button>
                ))}
              </div>
            </div>
            <Field
              label="或直接填写 CEFR / 蓝思值"
              value={draft.proficiency_value}
              onChange={(v) =>
                setDraft((d) => ({
                  ...d,
                  proficiency_system: /^[ABC][12]$/i.test(v.trim())
                    ? "CEFR"
                    : "LEXILE",
                  proficiency_value: v,
                }))
              }
              placeholder="例如：B2 或 1040L"
            />
          </div>
        )}

        {/* ── Branch B: topic ── */}
        {step === "topic" && (
          <div className="space-y-5">
            <StepHeading
              title="题材偏好"
              subtitle="将写入大纲叙事方向与目标词汇语境。"
            />
            <div className="grid gap-3 sm:grid-cols-2">
              {TOPIC_PRESETS.map((g) => (
                <button
                  key={g.id}
                  type="button"
                  onClick={() =>
                    setDraft((d) => ({ ...d, genre_preference: g.label }))
                  }
                  className={`rounded-2xl border px-4 py-4 text-left transition ${
                    draft.genre_preference === g.label
                      ? "border-moss bg-moss-mist/60 shadow-sm"
                      : "border-paper-line bg-paper hover:border-ink-muted/35"
                  }`}
                >
                  <span className="block font-semibold text-ink">{g.label}</span>
                  <span className="mt-1 block text-xs text-ink-muted">
                    {g.goalHint}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* ── Branch A: character ── */}
        {step === "character" && (
          <div className="space-y-5">
            <StepHeading
              title="主角设定"
              subtitle="名字、物种 / 外貌、性格 — 供定妆照与跨页一致性锚定。"
            />
            <Field
              label="主角设定（名字 / 物种 / 性格）"
              value={draft.character_profile}
              onChange={(v) =>
                setDraft((d) => ({ ...d, character_profile: v }))
              }
              placeholder="例如：Barnaby，好奇的红熊猫，戴单片眼镜"
            />
          </div>
        )}

        {/* ── Art / binding style (+ character for Branch B) ── */}
        {step === "art_style" && (
          <div className="space-y-5">
            <StepHeading
              title={
                draft.branch === "picture_book"
                  ? "插画风格"
                  : "角色设定与装帧风格"
              }
              subtitle="风格预设将写入 art_style，供 Art Director 使用。"
            />
            {draft.branch === "graded_reader" && (
              <Field
                label="主角或叙述视角设定"
                value={draft.character_profile}
                onChange={(v) =>
                  setDraft((d) => ({ ...d, character_profile: v }))
                }
                placeholder="例如：一位在实验室实习的高中生"
              />
            )}
            <div>
              <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                风格预设卡片
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                {styles.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() =>
                      setDraft((d) => ({ ...d, art_style: s.prompt }))
                    }
                    className={`rounded-2xl border px-4 py-3 text-left transition ${
                      draft.art_style === s.prompt
                        ? "border-moss bg-moss-mist/60 shadow-sm"
                        : "border-paper-line bg-paper hover:border-ink-muted/35"
                    }`}
                  >
                    <span className="block font-semibold text-ink">
                      {s.label}
                    </span>
                    <span className="mt-0.5 block text-xs text-ink-muted line-clamp-2">
                      {s.prompt}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ── Pages ── */}
        {step === "pages" && (
          <div className="space-y-5">
            <StepHeading
              title="目标页数"
              subtitle="影响章节切分与每页词数预算（4–40）。"
            />
            <PageChips
              value={draft.target_pages}
              options={[...pageOptions]}
              onChange={(n) => setDraft((d) => ({ ...d, target_pages: n }))}
            />
          </div>
        )}

        {/* ── Review ── */}
        {step === "review" && (
          <div className="space-y-5">
            <StepHeading
              title="确认画像后开始生成"
              subtitle="将创建后端 job，并提交 onboarding 答案启动大纲管线。"
            />
            <dl className="grid gap-3 rounded-2xl bg-paper p-4 text-sm ring-1 ring-paper-line sm:grid-cols-2">
              <ReviewRow
                label="版式"
                value={renderModeLabel(
                  draft.branch === "picture_book"
                    ? "PICTURE_BOOK"
                    : "GRADED_READER",
                )}
              />
              <ReviewRow
                label="读者"
                value={audienceLabel(draft.target_audience)}
              />
              <ReviewRow
                label="水平"
                value={
                  draft.proficiency_value
                    ? `${draft.proficiency_system ?? ""} ${draft.proficiency_value}`
                    : "—"
                }
              />
              <ReviewRow label="页数" value={String(draft.target_pages)} />
              <ReviewRow
                label="目标"
                value={
                  draft.learning_goal ||
                  (draft.age_or_grade
                    ? `年龄/年级：${draft.age_or_grade}`
                    : "—")
                }
              />
              <ReviewRow
                label="题材"
                value={draft.genre_preference || "—"}
              />
              <ReviewRow
                label="风格"
                value={
                  styles.find((s) => s.prompt === draft.art_style)?.label ||
                  draft.art_style ||
                  "—"
                }
              />
              <ReviewRow
                label="主角"
                value={draft.character_profile || "—"}
                wide
              />
            </dl>

            {submitError ? (
              <p className="rounded-xl bg-[color-mix(in_srgb,var(--lexile-out)_18%,white)] px-3 py-2 text-sm text-ink">
                {submitError}
              </p>
            ) : null}

            <button
              type="button"
              className="btn-primary w-full sm:w-auto"
              disabled={submitting || !canContinue || wake.waking}
              onClick={handleSubmit}
              title={
                wake.waking ? "后端冷启动中，请稍候再生成" : undefined
              }
            >
              {wake.waking ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              {submitting
                ? "提交中…"
                : wake.waking
                  ? "等待后端唤醒…"
                  : "开始生成大纲"}
            </button>
            {wake.waking ? (
              <p className="text-xs text-ink-muted">{wake.detail}</p>
            ) : null}
          </div>
        )}

        <div className="mt-8 flex items-center justify-between border-t border-paper-line pt-6">
          {isFirstStep ? (
            <span className="text-xs text-ink-muted">第 1 步 · 选择读者</span>
          ) : (
            <button
              type="button"
              className="btn-ghost"
              onClick={goBack}
              disabled={submitting}
            >
              <ArrowLeft className="h-4 w-4" />
              上一步
            </button>
          )}
          {step !== "review" && (
            <div className="flex flex-col items-end gap-1">
              <button
                type="button"
                className="btn-primary"
                onClick={goNext}
                disabled={!canContinue}
              >
                下一步
                <ArrowRight className="h-4 w-4" />
              </button>
              {wake.waking ? (
                <span className="inline-flex items-center gap-1 text-[11px] text-ink-muted">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  后端唤醒中，可继续填表
                </span>
              ) : null}
            </div>
          )}
        </div>
      </section>
    </Shell>
  );
}

function Shell({
  children,
  wake,
}: {
  children: React.ReactNode;
  wake?: ReturnType<typeof useBackendWake>;
}) {
  return (
    <div className="relative min-h-dvh overflow-hidden bg-paper-grain">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-72 bg-[radial-gradient(ellipse_at_top,_rgba(58,90,64,0.14),_transparent_60%)]"
      />
      <header className="relative mx-auto flex max-w-5xl items-center justify-between px-6 pb-2 pt-8">
        <div className="flex items-baseline gap-3">
          <h1 className="font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
            OmniBook
          </h1>
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">
            AI
          </span>
        </div>
        <p className="hidden text-sm text-ink-muted sm:block">
          定制阅读本生成器
        </p>
      </header>
      <main className="relative mx-auto max-w-5xl px-6 pb-16 pt-4">
        {wake ? (
          <div className="mb-5">
            <ApiWakeBanner status={wake} />
          </div>
        ) : null}
        {children}
      </main>
    </div>
  );
}

function StepHeading({
  title,
  subtitle,
}: {
  title: string;
  subtitle: string;
}) {
  return (
    <div>
      <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">
        {title}
      </h2>
      <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>
    </div>
  );
}

function BranchCard({
  selected,
  icon,
  title,
  description,
  onClick,
}: {
  selected: boolean;
  icon: React.ReactNode;
  title: string;
  description: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-2xl border p-5 text-left transition ${
        selected
          ? "border-moss bg-moss-mist/50 shadow-sm"
          : "border-paper-line bg-paper hover:border-ink-muted/35"
      }`}
    >
      <span
        className={`mb-3 inline-flex h-9 w-9 items-center justify-center rounded-xl ${
          selected ? "bg-moss text-paper-raised" : "bg-paper-raised text-moss"
        }`}
      >
        {icon}
      </span>
      <span className="block font-semibold text-ink">{title}</span>
      <span className="mt-1 block text-xs leading-relaxed text-ink-muted">
        {description}
      </span>
    </button>
  );
}

function AudienceChips({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { value: string; label: string }[];
  value: string | null;
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">
        {label}
      </p>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            onClick={() => onChange(o.value)}
            className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
              value === o.value
                ? "bg-ink text-paper-raised"
                : "bg-paper-raised ring-1 ring-paper-line text-ink-soft"
            }`}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-ink-muted">
        {label}
      </span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full rounded-xl border border-paper-line bg-paper-raised px-3.5 py-2.5 text-sm text-ink outline-none transition placeholder:text-ink-muted/70 focus:border-moss focus:ring-2 focus:ring-moss/20"
      />
    </label>
  );
}

function PageChips({
  value,
  options,
  onChange,
}: {
  value: number;
  options: number[];
  onChange: (n: number) => void;
}) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">
        目标页数 · {value} 页
      </p>
      <div className="flex flex-wrap gap-2">
        {options.map((n) => (
          <button
            key={n}
            type="button"
            onClick={() => onChange(n)}
            className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
              value === n
                ? "bg-ink text-paper-raised"
                : "bg-paper-raised ring-1 ring-paper-line text-ink-soft"
            }`}
          >
            {n}
          </button>
        ))}
      </div>
    </div>
  );
}

function ReviewRow({
  label,
  value,
  wide,
}: {
  label: string;
  value: string;
  wide?: boolean;
}) {
  return (
    <div className={wide ? "sm:col-span-2" : undefined}>
      <dt className="text-xs uppercase tracking-wider text-ink-muted">
        {label}
      </dt>
      <dd className="mt-0.5 font-medium text-ink">{value}</dd>
    </div>
  );
}
