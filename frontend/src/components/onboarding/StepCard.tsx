import type { ReactNode } from "react";

type StepCardProps = {
  step: number;
  title: string;
  description?: string;
  active?: boolean;
  children: ReactNode;
};

export function StepCard({
  step,
  title,
  description,
  active = true,
  children,
}: StepCardProps) {
  return (
    <section
      className={`surface-card p-5 transition sm:p-6 ${
        active
          ? "ring-1 ring-moss/30"
          : "opacity-70"
      }`}
      aria-current={active ? "step" : undefined}
    >
      <header className="mb-4 flex items-start gap-3">
        <span
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-moss font-display text-sm font-semibold text-paper-raised"
          aria-hidden
        >
          {step}
        </span>
        <div>
          <h2 className="font-display text-xl text-ink sm:text-2xl">{title}</h2>
          {description ? (
            <p className="mt-1 text-sm text-ink-muted">{description}</p>
          ) : null}
        </div>
      </header>
      <div>{children}</div>
    </section>
  );
}
