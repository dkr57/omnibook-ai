/**
 * OmniBook AI API client — mirrors FastAPI routes in backend/app/api/routes.py.
 *
 * M2–M3 surface (onboarding → outline → character anchor → illustrations):
 *   POST /api/books                              → empty job OR create+onboard
 *   POST /api/books/{job_id}/onboarding          → submit OnboardingAnswers
 *   GET  /api/books/{job_id}                     → JobStatusResponse
 *   GET  /api/books/{job_id}/payload             → BookPayload (incl. illustrations)
 *   GET  /api/books/{job_id}/chapters            → ChapterContent[]
 *   GET  /api/books/{job_id}/events              → JobEventSchema[]
 *   GET  /api/books/{job_id}/outline             → read outline (HITL)
 *   PUT  /api/books/{job_id}/outline             → save outline edits
 *   POST /api/books/{job_id}/outline/confirm     → confirm / regenerate outline
 *   POST /api/books/{job_id}/anchor/confirm      → lock / regenerate character sheet
 *   POST /api/books/{job_id}/illustrations/generate → kick illustration batch
 *
 * M4 surface (preview edit + PDF):
 *   POST /api/books/{job_id}/illustrations/redraw → partial single-image redraw
 *   POST /api/books/{job_id}/chapters/{i}/paragraphs/{j}/rewrite → inline paragraph
 *   POST /api/books/{job_id}/export-pdf           → Playwright PDF compile
 *
 * Base URL: NEXT_PUBLIC_API_BASE (fallbacks: NEXT_PUBLIC_API_URL, NEXT_PUBLIC_API_BASE_URL)
 * Default: http://localhost:8000
 */

import type {
  AnchorConfirmRequest,
  BookOutline,
  BookPayload,
  ChapterContent,
  ExportPdfResponse,
  IllustrationRedrawRequest,
  JobCreateResponse,
  JobEventSchema,
  JobState,
  JobStatusResponse,
  OnboardingAnswers,
  OutlineConfirmRequest,
  ParagraphRewriteRequest,
  ParagraphRewriteResponse,
} from "@/lib/types";

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE ??
  process.env.NEXT_PUBLIC_API_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000"
).replace(/\/$/, "");

/** Absolute API origin (no trailing slash). Always prefer this over relative `/books/...`. */
export function getApiBase(): string {
  return API_BASE;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public body?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let body: unknown;
    try {
      body = await res.json();
    } catch {
      body = await res.text().catch(() => undefined);
    }
    throw new ApiError(`API ${res.status}: ${path}`, res.status, body);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

function localJobId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `local-${Date.now()}`;
}

export const api = {
  baseUrl: API_BASE,

  /**
   * Create job shell, or create+onboard when answers are provided.
   * Backend: POST /api/books (empty → ONBOARDING_Q&A; body → routed outline).
   */
  createBook(answers?: OnboardingAnswers) {
    // Empty body → ONBOARDING_Q&A shell; JSON body → create+onboard in one shot.
    // Do NOT send `{}` — FastAPI would try to validate OnboardingAnswers and 422.
    return request<JobCreateResponse | JobStatusResponse>("/api/books", {
      method: "POST",
      ...(answers
        ? { body: JSON.stringify(answers) }
        : { body: undefined, headers: { "Content-Type": "application/json" } }),
    });
  },

  /** Submit wizard answers; backend Router maps → BookConfig + advances state. */
  submitOnboarding(jobId: string, answers: OnboardingAnswers) {
    return request<JobStatusResponse>(`/api/books/${jobId}/onboarding`, {
      method: "POST",
      body: JSON.stringify(answers),
    });
  },

  /**
   * Convenience: prefer single-shot POST /api/books with onboarding body.
   * Falls back to create → onboarding, then to a local placeholder job_id
   * if the backend is unreachable so the UI can still demo outline HITL.
   */
  async createBookFromOnboarding(answers: OnboardingAnswers): Promise<{
    job_id: string;
    state: string;
    outline?: BookOutline | null;
    offline?: boolean;
  }> {
    try {
      // Preferred M2 path: create + onboard in one request
      const created = await this.createBook(answers);
      if ("outline" in created || ("state" in created && created.state !== "ONBOARDING_Q&A")) {
        const status = created as JobStatusResponse;
        return {
          job_id: status.job_id,
          state: status.state,
          outline: status.outline,
        };
      }
      const status = await this.submitOnboarding(created.job_id, answers);
      return {
        job_id: status.job_id,
        state: status.state,
        outline: status.outline,
      };
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        const job_id = localJobId();
        if (typeof window !== "undefined") {
          sessionStorage.setItem(
            `omnibook:onboarding:${job_id}`,
            JSON.stringify(answers),
          );
        }
        return {
          job_id,
          state: "AWAITING_OUTLINE_CONFIRM",
          offline: true,
        };
      }
      throw err;
    }
  },

  getJob(jobId: string) {
    return request<JobStatusResponse>(`/api/books/${jobId}`);
  },

  getBookPayload(jobId: string) {
    return request<BookPayload>(`/api/books/${jobId}/payload`);
  },

  /** GET /api/books/{job_id}/chapters — chapter text status during TEXT_GENERATION_LOOP. */
  getChapters(jobId: string) {
    return request<ChapterContent[]>(`/api/books/${jobId}/chapters`);
  },

  /** GET /api/books/{job_id}/events — append-only pipeline event log. */
  getEvents(jobId: string) {
    return request<JobEventSchema[]>(`/api/books/${jobId}/events`);
  },

  /**
   * Persist outline edits without confirming text generation.
   * PUT /api/books/{job_id}/outline — offline/404 fallback keeps editor usable.
   */
  async updateOutline(
    jobId: string,
    outline: BookOutline,
  ): Promise<JobStatusResponse> {
    try {
      return await request<JobStatusResponse>(`/api/books/${jobId}/outline`, {
        method: "PUT",
        body: JSON.stringify(outline),
      });
    } catch (err) {
      if (
        err instanceof ApiError &&
        (err.status === 404 || err.status === 405 || err.status === 501)
      ) {
        if (typeof window !== "undefined") {
          sessionStorage.setItem(
            `omnibook:outline:${jobId}`,
            JSON.stringify(outline),
          );
        }
        try {
          const status = await this.getJob(jobId);
          return { ...status, outline };
        } catch {
          return {
            job_id: jobId,
            state: "AWAITING_OUTLINE_CONFIRM",
            outline,
            chapters: [],
            events: [],
          };
        }
      }
      throw err;
    }
  },

  confirmOutline(
    jobId: string,
    body: OutlineConfirmRequest = { confirmed: true },
  ) {
    return request<JobStatusResponse>(`/api/books/${jobId}/outline/confirm`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  /** Confirm with optional light edits (title / chapter titles / summaries / vocab). */
  confirmOutlineWithEdits(jobId: string, outline: BookOutline) {
    return this.confirmOutline(jobId, { outline, confirmed: true });
  },

  /** Reject outline → OUTLINE_GENERATION → Agent 2 re-plan (confirmed: false). */
  regenerateOutline(jobId: string, outline?: BookOutline | null) {
    return this.confirmOutline(jobId, {
      outline: outline ?? undefined,
      confirmed: false,
    });
  },

  /**
   * POST /api/books/{job_id}/anchor/confirm
   * - confirmed:true, regenerate:false → lock → ILLUSTRATION_BATCH_GEN → preview
   * - regenerate:true (or confirmed:false) → CHARACTER_ANCHOR_GEN → AWAITING_ANCHOR_CONFIRM
   */
  confirmAnchor(
    jobId: string,
    body: AnchorConfirmRequest = { confirmed: true, regenerate: false },
  ) {
    return request<JobStatusResponse>(`/api/books/${jobId}/anchor/confirm`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  /** Lock character reference sheet and start illustration batch. Offline → mock preview. */
  async lockCharacterAnchor(jobId: string): Promise<JobStatusResponse> {
    try {
      return await this.confirmAnchor(jobId, {
        confirmed: true,
        regenerate: false,
      });
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        return offlineAnchorStatus(jobId, "INTERACTIVE_PREVIEW_EDIT");
      }
      throw err;
    }
  },

  /** Regenerate character sheet (HITL reject path). Offline → mock sheet refresh. */
  async regenerateCharacterAnchor(jobId: string): Promise<JobStatusResponse> {
    try {
      return await this.confirmAnchor(jobId, {
        confirmed: false,
        regenerate: true,
      });
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        const stamp = Date.now();
        if (typeof window !== "undefined") {
          sessionStorage.setItem(
            `omnibook:anchor-rev:${jobId}`,
            String(stamp),
          );
        }
        return offlineAnchorStatus(jobId, "AWAITING_ANCHOR_CONFIRM", stamp);
      }
      throw err;
    }
  },

  /**
   * POST /api/books/{job_id}/illustrations/generate
   * Explicit batch kick (text-first gated). Prefer lockCharacterAnchor for HITL.
   */
  async generateIllustrations(jobId: string): Promise<JobStatusResponse> {
    try {
      return await request<JobStatusResponse>(
        `/api/books/${jobId}/illustrations/generate`,
        { method: "POST" },
      );
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        return offlineAnchorStatus(jobId, "INTERACTIVE_PREVIEW_EDIT");
      }
      throw err;
    }
  },

  /**
   * Illustration / preview progress snapshot.
   * Combines GET job status + payload illustrations; offline returns stub assets.
   */
  async getIllustrationStatus(jobId: string): Promise<{
    job_id: string;
    state: JobState;
    character_anchor_path?: string | null;
    illustrations: BookPayload["illustrations"];
    events: JobEventSchema[];
    offline?: boolean;
  }> {
    try {
      const [status, payload] = await Promise.all([
        this.getJob(jobId),
        this.getBookPayload(jobId).catch(() => null),
      ]);
      return {
        job_id: jobId,
        state: status.state,
        character_anchor_path:
          status.character_anchor_path ?? payload?.character_anchor_path ?? null,
        illustrations: payload?.illustrations ?? [],
        events: status.events ?? [],
      };
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        return {
          job_id: jobId,
          state: "ILLUSTRATION_BATCH_GEN",
          character_anchor_path: null,
          illustrations: [],
          events: [],
          offline: true,
        };
      }
      throw err;
    }
  },

  /**
   * Load full preview payload. Falls back to local mock book when offline / 404.
   */
  async loadBookPreview(jobId: string): Promise<BookPayload & { offline?: boolean }> {
    try {
      return await this.getBookPayload(jobId);
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        const { getMockBook } = await import("@/lib/mock-book");
        return { ...getMockBook(jobId), offline: true };
      }
      throw err;
    }
  },

  /**
   * POST /api/books/{job_id}/illustrations/redraw
   * Partial single-page redraw (siblings + character anchor unchanged).
   */
  async redrawIllustration(
    jobId: string,
    body: IllustrationRedrawRequest,
  ): Promise<BookPayload & { offline?: boolean }> {
    try {
      return await request<BookPayload>(
        `/api/books/${jobId}/illustrations/redraw`,
        { method: "POST", body: JSON.stringify(body) },
      );
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        // Offline / missing endpoint: mutate mock locally so UI can demo.
        const { getMockBook, mockRedrawIllustration } = await import(
          "@/lib/mock-book"
        );
        const payload = mockRedrawIllustration(getMockBook(jobId), body);
        return { ...payload, offline: true };
      }
      throw err;
    }
  },

  /**
   * POST /api/books/{job_id}/chapters/{chapter}/paragraphs/{para}/rewrite
   * Also tries blocks/{block_id}/rewrite alias. Offline → local stub save.
   */
  async rewriteParagraph(
    jobId: string,
    body: ParagraphRewriteRequest,
  ): Promise<ParagraphRewriteResponse> {
    const { chapter_index, paragraph_index, text, instruction } = body;
    const payload = {
      text,
      instruction: instruction ?? undefined,
      chapter_index,
      paragraph_index,
    };

    const paths = [
      `/api/books/${jobId}/chapters/${chapter_index}/paragraphs/${paragraph_index}/rewrite`,
      `/api/books/${jobId}/blocks/c${chapter_index}-p${paragraph_index}/rewrite`,
    ];

    let lastErr: unknown;
    for (const path of paths) {
      try {
        const res = await request<
          ParagraphRewriteResponse | ChapterContent | { text?: string }
        >(path, { method: "POST", body: JSON.stringify(payload) });
        if (res && typeof res === "object" && "paragraphs" in res) {
          const chapter = res as ChapterContent;
          return {
            text: chapter.paragraphs[paragraph_index] ?? text,
            chapter_index,
            paragraph_index,
            chapter,
          };
        }
        if (res && typeof res === "object" && "text" in res && res.text) {
          return {
            text: res.text,
            chapter_index,
            paragraph_index,
            chapter:
              "chapter" in res
                ? (res as ParagraphRewriteResponse).chapter
                : null,
          };
        }
        return {
          text,
          chapter_index,
          paragraph_index,
        };
      } catch (err) {
        lastErr = err;
        if (err instanceof ApiError && err.status !== 404 && err.status !== 405) {
          // Non-missing errors (422/409/500) still allow local stub so preview stays usable.
          if (err.status >= 500 || err.status === 501) continue;
        }
        continue;
      }
    }

    if (
      lastErr instanceof ApiError ||
      lastErr instanceof TypeError ||
      lastErr === undefined
    ) {
      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          `omnibook:para:${jobId}:${chapter_index}:${paragraph_index}`,
          text,
        );
      }
      return {
        text,
        chapter_index,
        paragraph_index,
        offline: true,
      };
    }
    throw lastErr;
  },

  /**
   * POST /api/books/{job_id}/export-pdf
   * Triggers Playwright compile of /print/{job_id}. Offline → open print route.
   */
  async exportPdf(jobId: string): Promise<ExportPdfResponse> {
    try {
      const res = await request<ExportPdfResponse>(
        `/api/books/${jobId}/export-pdf`,
        { method: "POST" },
      );
      let pdf_url =
        res.pdf_url ??
        (res.pdf_path
          ? resolveAssetUrl(res.pdf_path, jobId, "output.pdf")
          : null);
      // Never leave a same-origin relative `/books/...` — always absolute API.
      if (pdf_url && pdf_url.startsWith("/books/")) {
        pdf_url = `${API_BASE}${pdf_url}`;
      }
      if (pdf_url && pdf_url.startsWith("/print/")) {
        // Frontend print route — keep relative for Next.js, mark soft fallback.
        return {
          ...res,
          pdf_url,
          offline: true,
          message: res.message ?? "Opening browser print layout",
        };
      }
      return { ...res, pdf_url: pdf_url ?? res.pdf_url };
    } catch (err) {
      if (err instanceof ApiError || err instanceof TypeError) {
        return {
          job_id: jobId,
          state: "PDF_COMPILATION",
          pdf_url: `/print/${jobId}`,
          message: "Export API unavailable — opening print layout",
          offline: true,
        };
      }
      throw err;
    }
  },

  /**
   * Wake a sleeping Render free-tier API. Resolves when /health returns ok,
   * or rejects after timeout (caller shows friendly cold-start UI).
   */
  async wakeBackend(opts?: {
    timeoutMs?: number;
    signal?: AbortSignal;
  }): Promise<{ ok: boolean; cold: boolean; detail?: string }> {
    const timeoutMs = opts?.timeoutMs ?? 90_000;
    const started = Date.now();
    let attempt = 0;
    while (Date.now() - started < timeoutMs) {
      if (opts?.signal?.aborted) {
        return { ok: false, cold: true, detail: "aborted" };
      }
      attempt += 1;
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 12_000);
        const res = await fetch(`${API_BASE}/health`, {
          method: "GET",
          cache: "no-store",
          signal: opts?.signal ?? ctrl.signal,
        });
        clearTimeout(timer);
        if (res.ok) {
          return {
            ok: true,
            cold: attempt > 1 || Date.now() - started > 3_000,
            detail: `ready after ${attempt} attempt(s)`,
          };
        }
      } catch {
        // cold start / network — keep polling
      }
      await new Promise((r) => setTimeout(r, Math.min(2_000 + attempt * 500, 5_000)));
    }
    return { ok: false, cold: true, detail: "backend wake timed out" };
  },
};

/**
 * Map backend filesystem / relative paths to an absolute API URL.
 * NEVER returns a bare `/books/...` relative path (breaks cross-origin Render).
 */
export function resolveAssetUrl(
  path: string | null | undefined,
  jobId: string,
  fallbackFile = "character_anchor.png",
): string {
  if (!path || path.startsWith("offline://")) {
    return `${API_BASE}/books/${jobId}/images/${fallbackFile}`;
  }
  if (/^https?:\/\//i.test(path) || path.startsWith("data:")) {
    return path;
  }
  const normalized = path.replace(/\\/g, "/");
  // Absolute or relative filesystem paths that contain /books/{job}/...
  const booksIdx = normalized.lastIndexOf("/books/");
  if (booksIdx >= 0) {
    return `${API_BASE}${normalized.slice(booksIdx)}`;
  }
  // Leading /books or /api already API-relative
  if (normalized.startsWith("/books/") || normalized.startsWith("/api/")) {
    return `${API_BASE}${normalized}`;
  }
  // Bare filename under the job images dir
  const file = normalized.split("/").pop() || fallbackFile;
  return `${API_BASE}/books/${jobId}/images/${file}`;
}

/** Offline / demo SVG placeholder for the character reference sheet. */
export function mockCharacterSheetDataUrl(seed = "omnibook"): string {
  const label = encodeURIComponent(`Character Sheet · ${seed.slice(0, 8)}`);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#d7e4d9"/>
      <stop offset="55%" stop-color="#eef1f0"/>
      <stop offset="100%" stop-color="#d8ebe6"/>
    </linearGradient>
  </defs>
  <rect width="960" height="540" fill="url(#g)"/>
  <rect x="48" y="48" width="864" height="444" rx="24" fill="#f7f8f7" stroke="#cfd6d3" stroke-width="2"/>
  <circle cx="280" cy="240" r="72" fill="#3a5a40" opacity="0.85"/>
  <circle cx="480" cy="240" r="72" fill="#274032" opacity="0.75"/>
  <circle cx="680" cy="240" r="72" fill="#2a7a6e" opacity="0.8"/>
  <text x="480" y="400" text-anchor="middle" font-family="Georgia, serif" font-size="22" fill="#16232e">${label}</text>
  <text x="480" y="432" text-anchor="middle" font-family="ui-sans-serif,system-ui" font-size="13" fill="#5c6b78">Front · 3/4 · Profile · mock offline</text>
</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function offlineAnchorStatus(
  jobId: string,
  state: JobState,
  rev?: number,
): JobStatusResponse {
  return {
    job_id: jobId,
    state,
    character_anchor_path: rev
      ? `offline://character_anchor?rev=${rev}`
      : "offline://character_anchor",
    chapters: [],
    events: [
      {
        id: Date.now(),
        job_id: jobId,
        state,
        event_type:
          state === "INTERACTIVE_PREVIEW_EDIT"
            ? "preview_ready"
            : "awaiting_anchor_confirm",
        message:
          state === "INTERACTIVE_PREVIEW_EDIT"
            ? "Offline stub — illustrations skipped"
            : "Offline stub — character sheet ready",
        created_at: new Date().toISOString(),
      },
    ],
  };
}

/** Poll GET /api/books/{job_id} — no SSE endpoint on backend yet (events log is pollable). */
export async function pollJobStatus(
  jobId: string,
  options?: {
    intervalMs?: number;
    maxAttempts?: number;
    until?: (s: JobStatusResponse) => boolean;
    onTick?: (s: JobStatusResponse) => void;
    signal?: AbortSignal;
  },
): Promise<JobStatusResponse> {
  const intervalMs = options?.intervalMs ?? 2000;
  const maxAttempts = options?.maxAttempts ?? 45;
  const terminal: JobState[] = [
    "AWAITING_OUTLINE_CONFIRM",
    "AWAITING_ANCHOR_CONFIRM",
    "INTERACTIVE_PREVIEW_EDIT",
  ];
  const until = options?.until ?? ((s) => terminal.includes(s.state));

  let last: JobStatusResponse | null = null;
  for (let i = 0; i < maxAttempts; i++) {
    if (options?.signal?.aborted) {
      throw new DOMException("Aborted", "AbortError");
    }
    try {
      last = await api.getJob(jobId);
      options?.onTick?.(last);
      if (until(last)) return last;
    } catch (err) {
      if (i === maxAttempts - 1) throw err;
    }
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  if (!last) throw new ApiError("Poll failed: no status", 500);
  return last;
}
