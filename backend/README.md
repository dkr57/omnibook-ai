# OmniBook AI — Backend

FastAPI + SQLAlchemy async + SQLite backend for the OmniBook AI reading-book generator.

**Constraints:** zero local AI model weights; text-first pipeline; dual mode `PICTURE_BOOK` / `GRADED_READER` (`ACADEMIC_READER` alias → `GRADED_READER`).

## Setup

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium   # required for PDF export (STATE_9)
cp ../.env.example ../.env   # or backend/.env.example
```

## Run

From the `backend/` directory:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health: `GET http://localhost:8000/health`
- OpenAPI docs: `http://localhost:8000/docs`
- Book assets (images + PDF): `http://localhost:8000/books/{job_id}/...`

## Milestone 2–4 API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| POST | `/api/books` | Create empty job, or create+onboard when JSON body is sent |
| GET | `/api/books/{job_id}` | Job status |
| POST | `/api/books/{job_id}/onboarding` | Submit wizard answers (legacy two-step) |
| GET | `/api/books/{job_id}/outline` | HITL: read current outline |
| PUT | `/api/books/{job_id}/outline` | HITL: save outline edits (stay at `AWAITING_OUTLINE_CONFIRM`) |
| POST | `/api/books/{job_id}/outline/confirm` | Confirm outline → text loop (`confirm-outline` alias) |
| POST | `/api/books/{job_id}/anchor/regenerate` | HITL: regenerate character reference sheet |
| POST | `/api/books/{job_id}/anchor/confirm` | Lock character anchor → illustration batch (+ Vision QA) |
| POST | `/api/books/{job_id}/illustrations/generate` | Explicit illustration kickoff (text-first gated) |
| POST | `/api/books/{job_id}/illustrations/redraw` | Partial single-page redraw (`page_number` / `asset_id`) |
| POST | `/api/books/{job_id}/blocks/{block_id}/rewrite` | Partial paragraph rewrite (`instruction` or `text`) |
| POST | `/api/books/{job_id}/blocks/{block_id}/regenerate-image` | Block-scoped illustration redraw alias |
| POST | `/api/books/{job_id}/export-pdf` | STATE_9 Playwright PDF → `public/books/{job_id}/output.pdf` |
| GET | `/print/{job_id}` | Backend HTML print template (CI / no Next.js) |
| GET | `/api/books/{job_id}/chapters` | Approved / in-progress chapters |
| GET | `/api/books/{job_id}/payload` | Full book payload |
| GET | `/api/books/{job_id}/events` | Append-only event log (timestamps) |

Images land under `public/books/{job_id}/images/` (override with `PUBLIC_BOOKS_DIR`).

## Export PDF

After the job reaches `INTERACTIVE_PREVIEW_EDIT` (illustrations ready):

```bash
# With mock AI (default USE_MOCK_AI=true)
curl -X POST "http://localhost:8000/api/books/{job_id}/export-pdf"
```

Response includes:

- `pdf_path` — absolute path to `…/books/{job_id}/output.pdf`
- `pdf_url` — `/books/{job_id}/output.pdf` (served by FastAPI StaticFiles)
- `state` — `PDF_COMPILATION`
- `expected_min_pages` — cover + half-title + TOC + chapters + back

**How rendering works**

1. Prefer live frontend `http://127.0.0.1:3000/print/{job_id}` when it returns HTML that includes the `job_id` and chapter content (`OMNIBOOK_PRINT_URL` overrides the URL).
2. Otherwise Playwright loads the **backend** self-contained HTML written to `public/books/{job_id}/print.html` (also available at `GET /print/{job_id}`).
3. Pytest sets `OMNIBOOK_FORCE_BACKEND_PRINT=1` so CI never depends on Next.js (stubs returning 200 are ignored).

Requires Chromium once per machine:

```bash
playwright install chromium
```

## Tests

```bash
cd backend
source .venv/bin/activate
playwright install chromium   # first time only
pytest -q
```

Mode alias: `ACADEMIC_READER` is accepted and normalized to canonical `GRADED_READER`.

## Env

See `.env.example` (repo root and/or `backend/.env.example`):

- `GEMINI_API_KEY`, `IMAGE_API_KEY`
- `USE_MOCK_AI=true`
- `DATABASE_URL=sqlite+aiosqlite:///./omnibook.db`
- `PUBLIC_BOOKS_DIR` — optional override for book asset root
- `OMNIBOOK_PRINT_URL` — optional full frontend print URL override
- `OMNIBOOK_FORCE_BACKEND_PRINT=1` — always use backend HTML (pytest default)
- `OMNIBOOK_USE_FRONTEND_PRINT=0` — disable frontend print preference
