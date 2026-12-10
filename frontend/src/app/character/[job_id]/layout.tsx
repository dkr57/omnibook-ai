import { Suspense, type ReactNode } from "react";

export default function CharacterLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-dvh items-center justify-center text-sm text-ink-muted">
          加载定妆照页…
        </div>
      }
    >
      {children}
    </Suspense>
  );
}
