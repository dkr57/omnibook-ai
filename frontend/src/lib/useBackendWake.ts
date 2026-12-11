"use client";

import { useEffect, useState } from "react";
import { api, getApiBase } from "@/lib/api";

export type BackendWakeState = "checking" | "waking" | "ready" | "offline";

export type BackendWakeStatus = {
  state: BackendWakeState;
  detail: string;
  ready: boolean;
  waking: boolean;
};

/**
 * Silently wake a sleeping Render free-tier API via GET /health.
 * Shared by homepage banner and wizard Next/Submit affordances.
 */
export function useBackendWake(timeoutMs = 90_000): BackendWakeStatus {
  const [state, setState] = useState<BackendWakeState>("checking");
  const [detail, setDetail] = useState(`连接 ${getApiBase()}…`);

  useEffect(() => {
    const ctrl = new AbortController();
    let cancelled = false;

    (async () => {
      setState("waking");
      setDetail(`正在唤醒后端 ${getApiBase()}…`);
      const result = await api.wakeBackend({
        timeoutMs,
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
            "后端暂未响应 — 仍可预览样书；提交时会自动重试或离线演示",
        );
      }
    })();

    return () => {
      cancelled = true;
      ctrl.abort();
    };
  }, [timeoutMs]);

  return {
    state,
    detail,
    ready: state === "ready",
    waking: state === "checking" || state === "waking",
  };
}
