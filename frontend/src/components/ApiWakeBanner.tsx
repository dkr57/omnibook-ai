"use client";

import { Loader2, Server, WifiOff } from "lucide-react";
import {
  useBackendWake,
  type BackendWakeStatus,
} from "@/lib/useBackendWake";

type Props = {
  /** Optional external wake status (share one hook with the wizard). */
  status?: BackendWakeStatus;
};

/**
 * Friendly cold-start banner. Hidden when backend is already warm.
 */
export function ApiWakeBanner({ status: external }: Props) {
  const internal = useBackendWake();
  const status = external ?? internal;
  const { state, detail } = status;

  if (state === "ready" && !detail.includes("冷启动")) {
    return null;
  }

  const tone =
    state === "offline"
      ? "border-amber-300/80 bg-amber-50 text-amber-950"
      : state === "ready"
        ? "border-moss/30 bg-moss-mist/50 text-ink"
        : "border-paper-line bg-white/80 text-ink-muted";

  return (
    <div
      className={`flex w-full items-center gap-3 rounded-2xl border px-4 py-3 text-sm shadow-sm backdrop-blur ${tone}`}
      role="status"
      aria-live="polite"
    >
      {state === "waking" || state === "checking" ? (
        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-moss" />
      ) : state === "offline" ? (
        <WifiOff className="h-4 w-4 shrink-0" />
      ) : (
        <Server className="h-4 w-4 shrink-0 text-moss" />
      )}
      <div className="min-w-0 flex-1">
        <p className="font-medium">
          {state === "waking" || state === "checking"
            ? "后端冷启动中"
            : state === "offline"
              ? "后端未响应"
              : "后端已唤醒"}
        </p>
        <p className="truncate text-xs opacity-80">{detail}</p>
      </div>
    </div>
  );
}
