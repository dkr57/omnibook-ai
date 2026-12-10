# OmniBook AI（定制阅读本生成器）

全龄段高定级 AI 定制阅读本生成引擎。本地 FastAPI + Next.js，推理与生图走云端免费层网关（零本地模型权重）。

权威规格见 [`产品与系统规格.md`](./产品与系统规格.md)（SPEC v2.0）。  
**Milestone 1–4 已落地**（Mock 模式可全链路跑通；后端 pytest **19 passed**）。

## 架构红线

1. **文先图后** — 全书正文定稿后才生图  
2. **双模式** — `PICTURE_BOOK` / `GRADED_READER` 隔离  
3. **主角定妆照锚定** — 内页插画必须带参考图  
4. **确定性难度门控** — `textstat` + 词表，不只靠 LLM  
5. **人机断点** — 大纲确认、定妆照锁定  
6. **零本地模型** — 仅云端 API + Mock 模式  

## 快速启动（本地）

```bash
# 后端
cd backend
source .venv/bin/activate   # 或 python3.12 -m venv .venv && pip install -r requirements.txt
playwright install chromium # 首次 PDF 导出需要
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 前端（另开终端）
cd frontend
npm install && npm run dev
```

- API Docs: http://localhost:8000/docs  
- App: http://localhost:3000  
- 复制 [`.env.example`](./.env.example) → `.env`（默认 `USE_MOCK_AI=true`）

## Deploy on Render（公开访问）

仓库根目录已有 [`render.yaml`](./render.yaml) Blueprint（免费 Web Service ×2：`omnibook-api` + `omnibook-web`）。

1. 公开仓库已就绪：https://github.com/dkr57/omnibook-ai  
2. 打开 [Render Blueprints](https://dashboard.render.com/blueprints) → **New Blueprint Instance** → 选 `dkr57/omnibook-ai`  
3. Apply → 等待两台服务 build 完成  
4. **已部署公开地址：**
   - 前端：https://omnibook-web-atqp.onrender.com  
   - API：https://omnibook-api-atqp.onrender.com  
   - API Docs：https://omnibook-api-atqp.onrender.com/docs  
5. 免费实例闲置约 15 分钟会休眠，首次访问需等 ~1 分钟冷启动  

`NEXT_PUBLIC_API_BASE` 会自动指向 API 服务的 `RENDER_EXTERNAL_URL`。CORS 已允许 `*.onrender.com`。

## 产品流

`/` 向导 → `/outline/[job_id]` → 正文生成 → `/character/[job_id]` → `/book/[job_id]` → 导出 PDF  

离线演示：`/book/demo-picture-001`、`/book/demo-graded-001`、`/print/demo-graded-001`

## 主要 API

| Method | Path | 说明 |
|--------|------|------|
| POST | `/api/books` | 创建 / 一键 onboarding |
| GET/PUT | `/api/books/{id}/outline` | 大纲 HITL |
| POST | `/api/books/{id}/outline/confirm` | 确认大纲 → 文本循环 |
| POST | `/api/books/{id}/anchor/confirm` | 锁定定妆照 → 插画 |
| POST | `/api/books/{id}/illustrations/redraw` | 单图重绘 |
| POST | `/api/books/{id}/export-pdf` | Playwright 导出 PDF |
| GET | `/books/{id}/...` | 静态插画 / PDF |

```bash
cd backend && .venv/bin/pytest -q
```

## 状态机（SPEC §4）

`ONBOARDING_Q&A` → `OUTLINE_GENERATION` → `AWAITING_OUTLINE_CONFIRM` → `TEXT_GENERATION_LOOP` → `CHARACTER_ANCHOR_GEN` → `AWAITING_ANCHOR_CONFIRM` → `ILLUSTRATION_BATCH_GEN` → `INTERACTIVE_PREVIEW_EDIT` → `PDF_COMPILATION`
