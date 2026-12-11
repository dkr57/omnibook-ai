"use client";

import { useEffect, useState } from "react";
import { Loader2, Server, WifiOff } from "lucide-react";
import { api, getApiBase } from "@/lib/api";

type WakeState = "checking" | "ready" | "waking" | "offline";

/**
 * On homepage mount, ping the Render API `/health` to wake a free-tier sleep.
 * Shows a friendly banner while the backend cold-starts (~30–60s).
 */
export function ApiWakeBanner() {
  const [state, setState] = useState<WakeState>("checking");
  const [detail, setDetail] = useState<string>("");

  useEffect(() => {
    const ctrl = new AbortController();
    let cancelled = false;

    (async () => {
      setState("waking");
      setDetail(`正在唤醒后端 ${getApiBase()} …`);
      const result = await api.wakeBackend({
        timeoutMs: 90_000,
        signal: ctrl.signal,
      });
      if (cancelled) return;
      if (result.ok) {
        setState("ready");
        setDetail(result.cold ? "后端已就绪（刚完成冷启动）" : "后端在线");
      } else {
        setState("offline");
        setDetail(
          result.detail ||
            "后端暂时不可用 — 仍可离线演示；提交表单时会自动重试",
        );
      }
    })();

    return () => {
      cancelled = true;
      ctrl.abort();
    };
  }, []);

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
      className={`mx-auto flex w-full max-w-3xl items-center gap-3 rounded-2xl border px-4 py-3 text-sm shadow-sm backdrop-blur ${tone}`}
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
