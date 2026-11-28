# Accelerator: configure the personal secretary without rewriting the loop

Someone else (or future-you) should be able to reuse this project by **editing env + fixtures**, not forking `loop.py`.

## Assumptions

- Python **3.11+**, macOS/Linux shell.
- LLM via **Mammouth** OpenAI-compatible API (or any compatible base URL).
- **Fixtures** for calendar / tasks / mail until you opt into Step 14 live backends.
- Calendar **writes are HITL-gated** (`SECRETARY_HITL_REQUIRED=true` by default).
- Single-user local CLI / optional console — not multi-tenant, no BAA claimed.

## Install (5 minutes)

```bash
cd agent_demo
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Edit .env: set MAMMOUTH_API_KEY (and optional knobs below)
python scripts/hello.py
python -m pytest tests/ -q
```

Use **this** `.venv`. A parent-repo venv may ship another PyPI package named `secretary`.

## Local consoles (optional UI)

Personal local UIs only — **no auth**; bind to `127.0.0.1`.

### React + FastAPI

```bash
# terminal 1
pip install -e ".[ui,dev]"
python -m secretary.api          # http://127.0.0.1:8765

# terminal 2
cd ui && npm install && npm run dev
# open http://127.0.0.1:5173  (Vite proxies /api → :8765)
```

HITL: Propose/Organize return a proposal first; **Approve & apply** re-POSTs with `approve=true`.  
Monitor: SSE metrics (`GET /api/metrics/stream`), audit tail, dismissed reminder ids.

### Streamlit (same agent, no Node)

```bash
pip install -e ".[ui]"
streamlit run streamlit_app.py --server.address 127.0.0.1
```

Calls `loop.py` / `metrics.STORE` in-process (does not require the FastAPI server).  
HITL and monitor tabs mirror the React console. Metrics are per Streamlit process (separate from the API process if both run).

## Parameter knobs (no code changes)

| Env var | Default | What it changes |
|---------|---------|-----------------|
| `MAMMOUTH_API_KEY` | _(required)_ | Auth |
| `MAMMOUTH_BASE_URL` | `https://api.mammouth.ai/v1` | API host |
| `SECRETARY_MODEL` | `claude-sonnet-5-5` | **Pinned** live model |
| `SECRETARY_ROLLBACK_MODEL` | `claude-sonnet-5-5` | Prior pin for rollback |
| `SECRETARY_PROMPT_VERSION` | `2026-11-28.v1` | Prompt bundle id (metadata) |
| `SECRETARY_TZ` | `Europe/Paris` | IANA timezone |
| `SECRETARY_LANG` | `fr` | Output language hint (`fr` \| `en`) |
| `SECRETARY_WORK_START` | `09:00` | Free-slot / organize window start |
| `SECRETARY_WORK_END` | `18:00` | Free-slot / organize window end |
| `SECRETARY_DATA` | `fixtures` | `fixtures` now; `imap` later (Step 14) |
| `SECRETARY_HITL_REQUIRED` | `true` | `false` = auto-approve on apply (**demo only**) |

Worked example — NYC afternoon hours, English:

```bash
export SECRETARY_TZ=America/New_York
export SECRETARY_LANG=en
export SECRETARY_WORK_START=13:00
export SECRETARY_WORK_END=21:00
python -m secretary agenda --date 2026-11-25 --mode workflow
```

## Swap data without touching the loop

1. Edit `fixtures/calendar.json`, `fixtures/tasks.json`, `fixtures/emails.json`.
2. Keep schemas stable (ids, ISO datetimes, `open|done`, etc.) so graders still apply.
3. Do **not** mutate fixtures at runtime — writes go to `data/calendar_mutations.json`.

Live IMAP/MCP is **optional Step 14**; keep `SECRETARY_DATA=fixtures` until then.

## Commands (smoke)

```bash
python -m secretary agenda --date 2026-11-25 --mode workflow
python -m secretary mail --limit 5 --mode workflow
python -m secretary remind --date 2026-11-25
python -m secretary propose-schedule "30 min with Alex on 2026-12-01 afternoon" --date 2026-12-01
# writes only after explicit HITL:
python -m secretary propose-schedule "..." --date 2026-12-01 --approve
```

Morning brief for coding agents: `skills/morning-brief/SKILL.md` (relative paths only).

## Eval gate (promote / rollback)

```bash
python -m evals.run_eval
python -m evals.run_eval --suite mail
python -m evals.run_eval --suite reminders
python -m evals.run_eval --suite proposals
```

Baselines and promotion rule: `evals/BASELINE.md`.  
Ship gate narrative: `docs/SHIP_CHECKLIST.md`.

**Rollback:** set `SECRETARY_MODEL` to `SECRETARY_ROLLBACK_MODEL` (or a previously validated pin) and re-run evals.

## Audit story

- App HITL: proposal JSON always `needs_confirmation=true`; writes need `--approve*`.
- Coding-agent hooks (Claude Code / Cursor third-party): `.claude/hooks/deny_secrets.py` + `audit_writes.py` → `data/audit.log` (gitignored).
- Never put API keys or `.env` bodies in the audit log.

## What not to fork

Leave alone unless you are extending the product:

- `src/secretary/loop.py` — workflow/agent loops
- `src/secretary/client.py` — retries / streaming commit rules
- HITL gate in `tools/registry.py` (`approved=True` only)

Prefer new fixtures, prompts, eval cases, or env knobs first.

## Licensing / sharing

Personal learning project under the Claude Certified Developer practice path.  
Before publishing: scrub personal names from fixtures, confirm you may share prompt text, and keep secrets out of the tree.
