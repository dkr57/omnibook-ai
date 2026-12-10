"use client";

type Choice = {
  id: string;
  label: string;
  detail?: string;
};

type ChoiceGridProps = {
  options: readonly Choice[];
  value: string | null;
  onChange: (id: string) => void;
  columns?: 2 | 3 | 4;
};

export function ChoiceGrid({
  options,
  value,
  onChange,
  columns = 2,
}: ChoiceGridProps) {
  const colClass =
    columns === 4
      ? "sm:grid-cols-4"
      : columns === 3
        ? "sm:grid-cols-3"
        : "sm:grid-cols-2";

  return (
    <div className={`grid gap-2 ${colClass}`}>
      {options.map((opt) => {
        const selected = value === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => onChange(opt.id)}
            className={`rounded-xl border px-3 py-3 text-left text-sm transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-moss ${
              selected
                ? "border-moss bg-moss-mist/70 text-ink"
                : "border-paper-line bg-paper-raised/80 text-ink-soft hover:border-moss/35"
            }`}
          >
            <span className="font-medium">{opt.label}</span>
            {opt.detail ? (
              <span className="mt-1 block text-xs text-ink-muted">
                {opt.detail}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
