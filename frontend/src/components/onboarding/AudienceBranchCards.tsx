"use client";

import { BookOpen, GraduationCap } from "lucide-react";
import type { OnboardingBranch } from "@/lib/types";

type AudienceBranchCardsProps = {
  value: OnboardingBranch | null;
  onSelect: (branch: OnboardingBranch) => void;
};

const BRANCHES: {
  id: OnboardingBranch;
  title: string;
  subtitle: string;
  detail: string;
  icon: typeof BookOpen;
}[] = [
  {
    id: "picture_book",
    title: "幼龄儿童 / 小学低年级",
    subtitle: "Picture Book",
    detail: "绘本跨页、亲子互动、严格控词与大图叙事",
    icon: BookOpen,
  },
  {
    id: "graded_reader",
    title: "初高中 / 四六级 / 雅思备考",
    subtitle: "Graded Reader",
    detail: "侧边栏生词、长难句拆解、章节阅读理解",
    icon: GraduationCap,
  },
];

/** Dual-audience branch picker — reusable shell for onboarding step 1. */
export function AudienceBranchCards({
  value,
  onSelect,
}: AudienceBranchCardsProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {BRANCHES.map((branch) => {
        const Icon = branch.icon;
        const selected = value === branch.id;
        return (
          <button
            key={branch.id}
            type="button"
            onClick={() => onSelect(branch.id)}
            className={`group flex flex-col items-start rounded-xl border p-4 text-left transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-moss ${
              selected
                ? "border-moss bg-moss-mist shadow-sm"
                : "border-paper-line bg-paper hover:border-moss/40 hover:bg-paper-raised"
            }`}
          >
            <span
              className={`mb-3 inline-flex h-10 w-10 items-center justify-center rounded-lg ${
                selected
                  ? "bg-moss text-paper-raised"
                  : "bg-paper-raised text-moss"
              }`}
            >
              <Icon className="h-5 w-5" aria-hidden />
            </span>
            <span className="text-xs font-medium uppercase tracking-wide text-moss">
              {branch.subtitle}
            </span>
            <span className="mt-1 font-display text-lg text-ink">
              {branch.title}
            </span>
            <span className="mt-2 text-sm leading-relaxed text-ink-muted">
              {branch.detail}
            </span>
          </button>
        );
      })}
    </div>
  );
}
