# OmniBook AI — Frontend

Next.js 14 (App Router) + TypeScript + Tailwind CSS + Lucide Icons.

**Milestone 2:** dual-branch dynamic onboarding wizard + outline confirmation HITL.

## Setup

```bash
cd frontend
cp .env.example .env.local
npm install
```

## Develop

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

Backend (optional for offline demo): FastAPI at `http://localhost:8000`.

| Script | Purpose |
| --- | --- |
| `npm run dev` | Local development server |
| `npm run build` | Production build |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run lint` | ESLint |

## Demo the M2 wizard flow

1. Open `/` — **OmniBook AI** hero + step wizard.
2. **Branch A (绘本):** 幼龄 → 年龄 → 蓝思/盲测短句 → 主角 → 画风卡片 → 页数 → 确认.
3. **Branch B (精读):** 备考 → 目标 → CEFR 对照卡 → 题材 → 风格 → 页数 → 确认.
4. Submit creates a job (`POST /api/books` with onboarding body). UI polls until `AWAITING_OUTLINE_CONFIRM`, then navigates to `/outline/[job_id]`.
5. On the outline page: edit title / chapter titles / summaries / vocab chips → **确认大纲** kicks `POST .../outline/confirm` → text-gen progress panel polls job + chapters.
6. If the API is down, the wizard still advances with `?offline=1` and a mock outline.

## Routes

| Path | Role |
| --- | --- |
| `/` | Hero **OmniBook AI** + dual-audience onboarding wizard |
| `/outline/[job_id]` | Outline editor + confirm HITL + text-gen progress |
| `/book/[job_id]` | Book preview shell (M4 typography later) |
| `/print/[job_id]` | Playwright print layout (no toolbar) |

## Environment

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

## API client (`src/lib/api.ts`)

| Method | Route |
| --- | --- |
| `createBook` / `createBookFromOnboarding` | `POST /api/books` |
| `submitOnboarding` | `POST /api/books/{id}/onboarding` |
| `getJob` | `GET /api/books/{id}` |
| `getChapters` | `GET /api/books/{id}/chapters` |
| `getEvents` | `GET /api/books/{id}/events` |
| `updateOutline` | `PUT /api/books/{id}/outline` *(stub — see TODO)* |
| `confirmOutline` / `confirmOutlineWithEdits` | `POST /api/books/{id}/outline/confirm` |
| `regenerateOutline` | same confirm route with `confirmed: false` |

## Brand

Cool stone paper + moss/ink (CSS variables in `src/app/globals.css`). Local Geist fonts — no Google Fonts fetch.
