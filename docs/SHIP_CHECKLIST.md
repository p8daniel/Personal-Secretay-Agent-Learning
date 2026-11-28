# Pre-ship production gate

Copied from playbook **§5** (`docs/claude_certified_developer/apply-to-real-project.md`).  
Filled for Learning Path **Step 15** on **2026-11-28**. Be honest — unchecked items are intentional gaps or deferred.

**v1 scope:** fixtures-first personal CLI; Step 14 live IMAP/MCP deferred.

---

## Correctness

- [x] Design doc has success criteria, failures, budget, trust boundary. → `docs/DESIGN.md`
- [x] Eval suite exists; grader matches output type; judge calibrated if used. → code graders only (no LLM-as-judge); suites in `evals/`
- [x] Unit + functional + **integration** + E2E coverage for critical path. → `tests/` (hooks, HITL, loop paths); CLI smoke via evals
- [x] Traces available for failed cases. → stderr `metrics …`; tool_trace on loop results; `data/audit.log` for write-ish Claude Code/Cursor hooks

## Agent / API correctness

- [x] Tool descriptions have use + exclude conditions. → `src/secretary/tools/*`
- [x] tool_use / tool_result id pairing correct; thinking blocks carried back if used. → OpenAI-compatible `tool_calls` loop in `client.py` / `loop.py` (no Anthropic thinking blocks in v1)
- [x] Streaming handler only commits after complete stream. → `streaming.py` assemble then commit; discard on interrupt
- [x] Context measured against **production-sized** tool outputs. → fat fixtures + `compact_tool_result` / `scripts/measure_context.py` (live MCP sizes still TBD at Step 14)
- [x] HITL on irreversible actions; exit conditions explicit. → `hitl.py`, `--approve*`, `SECRETARY_HITL_REQUIRED` (default true)
- [x] Memory scope matches cross-session needs. → dismissed task ids only in `data/memory.json`

## Ops

- [x] Retriable vs terminal handling implemented; tool errors flagged `is_error`. → `errors.py` + registry
- [x] Per-call metrics: tokens, latency, errors. → `metrics.py`
- [x] Model ID pinned; prior version retained; promote gated on eval. → `SECRETARY_MODEL` / `SECRETARY_ROLLBACK_MODEL` + `evals/BASELINE.md`
- [x] Cost of multi-agent fan-out justified. → N/A (single-agent CLI; no fan-out)

## Security & config

- [x] Untrusted content treated as data; action boundary enforced by hook. → mail prompts + write tools not registered for mail; Claude Code/Cursor hooks for `.env` / audit
- [x] No secrets in git / `.mcp.json` / settings. → `.env` gitignored; no `.mcp.json` yet
- [x] Claude Code mode + deny rules match risk; sensitive paths denied. → `.claude/settings.json` + `deny_secrets.py`
- [x] CLAUDE.md lean; critical rules hooked. → short `CLAUDE.md` + `.claude/rules/` + hooks
- [ ] MCP transport/scope match sharing intent; OAuth/env auth correct per env. → **Deferred (Step 14)** — fixtures only
- [x] Compliance path (BAA, residency, FedRAMP, etc.) named and configured. → **N/A for v1 personal use**; Mammouth/provider ToS assumed; no BAA claimed

## Reuse (if others will touch this)

- [x] Customer-specific values parameterized. → TZ, lang, work hours, model, data backend, HITL flag (see `docs/accelerator.md`)
- [x] Assumptions + install steps documented. → `docs/accelerator.md`, `.env.example`
- [x] Eval + audit log story bundled. → `evals/BASELINE.md` + `data/audit.log` via hooks
- [x] Paths portable; env vars listed. → relative paths in skills; env table in accelerator

---

## Promote / rollback (quick reference)

| Knob | Value (ship) |
|------|----------------|
| Live model | `claude-sonnet-5-5` (`SECRETARY_MODEL`) |
| Rollback model | `claude-sonnet-5-5` (`SECRETARY_ROLLBACK_MODEL`) — same pin until a second model is validated |
| Prompt bundle | `PROMPT_VERSION=2026-11-28.v1` in `config.py` |
| Agenda baseline | **10.0 / 10** (`evals/BASELINE.md`) |
| Soft gate | average ≥ 7.0 |

**Promote rule:** change model/prompts/tools → re-run all eval suites → keep only if scores hold or baseline is intentionally updated.

**Rollback:** set `SECRETARY_MODEL=$SECRETARY_ROLLBACK_MODEL` (or prior pin) and re-run evals.
