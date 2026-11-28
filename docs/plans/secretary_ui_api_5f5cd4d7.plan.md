---
name: Secretary UI API
overview: Add a FastAPI backend that wraps existing secretary loop/metrics, plus a small React+Vite console to run jobs, confirm HITL writes, and monitor metrics/audit logs — without rewriting the agent core.
todos:
  - id: api-skeleton
    content: FastAPI app + health/metrics/audit/memory routes; pyproject [ui] extra
    status: completed
  - id: api-jobs
    content: Job routes wrapping loop.py with HITL approve=false by default
    status: completed
  - id: api-sse
    content: SSE metrics stream endpoint
    status: completed
  - id: ui-spa
    content: "React+Vite console: Run + HITL + Monitor panels"
    status: completed
  - id: tests-docs
    content: TestClient HITL/metrics tests; CLAUDE.md + accelerator run instructions
    status: completed
isProject: false
---

# Secretary console: FastAPI + React UI

## Decision locked

- **Stack:** FastAPI API + React/Vite SPA (your choice **B**)
- **MVP scope:** run jobs + metrics/logs monitor + HITL approve on propose/organize (not a full job-history DB or per-action approve matrix in v1)
- **Constraint:** keep [`src/secretary/loop.py`](agent_demo/src/secretary/loop.py) / tools / HITL as source of truth; UI is a thin client

```mermaid
flowchart LR
  UI["React console"]
  API["FastAPI secretary.api"]
  Loop["loop.py HITL metrics"]
  Data["data/ audit memory mutations"]

  UI -->|"REST + SSE"| API
  API --> Loop
  API --> Data
```

## Backend (`agent_demo`)

Add package [`src/secretary/api/`](agent_demo/src/secretary/api/):

- `app.py` — FastAPI app, CORS for Vite `localhost:5173`
- `routes_jobs.py` — sync job endpoints calling existing functions:
  - `POST /api/agenda` → `generate_agenda_for_date` / workflow|agent
  - `POST /api/mail` → `summarize_mailbox`
  - `POST /api/remind` → `generate_reminders_for_date`
  - `POST /api/propose` → `propose_calendar_change` with `apply` + `approve_all` only when body `approve: true`
  - `POST /api/organize` — same HITL pattern
- `routes_monitor.py`:
  - `GET /api/metrics` → `metrics.STORE.summary()` + recent `CallRecord`s (JSON)
  - `POST /api/metrics/clear`
  - `GET /api/audit` → tail `data/audit.log` (JSONL lines)
  - `GET /api/memory` → dismissed ids
  - `GET /api/health` → model pin / prompt version / hitl_required (no secrets)
- `routes_stream.py` — `GET /api/metrics/stream` SSE: push summary every ~1s while UI is open (simple monitoring without polling spam)
- Optional thin adapter: serialize dataclass records; never return API keys

Deps: add optional extra in [`pyproject.toml`](agent_demo/pyproject.toml):

```toml
ui = ["fastapi>=0.115", "uvicorn[standard]>=0.32"]
```

Entry: `python -m secretary.api` or script `secretary-ui-api`.

**HITL rule:** default `approve=false` on write endpoints; UI must show proposal JSON first, then a second call with `approve=true` (mirrors CLI `--approve`).

## Frontend (`agent_demo/ui/`)

Vite + React + TypeScript SPA:

- **Run panel:** date, mode (workflow/agent), buttons Agenda / Mail / Remind / Propose / Organize; JSON result viewer
- **HITL panel:** after propose/organize without approve, show proposal + **Approve & apply** button that re-POSTs with `approve: true`
- **Monitor panel:** metrics summary (calls, errors, avg latency, tokens), recent call table; live via SSE; link/tail audit log; dismissed memory list
- Single-page composition (not a dashboard grid of competing cards): primary “Run” composition + secondary “Monitor” section below
- Vite proxy `/api` → `http://127.0.0.1:8765`

## Tests & docs

- API tests with `TestClient`: health, metrics shape, propose without approve does not mutate, write blocked path still HITL
- Update [`CLAUDE.md`](agent_demo/CLAUDE.md) + [`docs/accelerator.md`](agent_demo/docs/accelerator.md) with:
  - `pip install -e ".[ui]"` / `npm install` in `ui/`
  - `uvicorn` + `npm run dev` commands
- Note: console is **local personal use**; no auth in v1 (bind `127.0.0.1` only)

## Out of scope (v1)

- Auth / multi-user
- Persisted job history DB
- Per-action approve IDs UI (blanket approve after reviewing proposal is enough)
- Replacing Claude Code audit hooks (still complementary)
