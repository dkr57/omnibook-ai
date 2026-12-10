import { Suspense, type ReactNode } from "react";

export default function OutlineLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-dvh items-center justify-center text-sm text-ink-muted">
          加载大纲页…
        </div>
      }
    >
      {children}
    </Suspense>
  );
}
