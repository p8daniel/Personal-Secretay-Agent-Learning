# Personal Secretary — Progress

Single place to see **done** vs **still to do**.  
Update checkboxes as you finish work. Details live in [`LEARNING_PATH.md`](LEARNING_PATH.md) and [`DESIGN.md`](DESIGN.md).

**Last updated:** 2026-11-25

---

## Overall

| | Count |
|--|------:|
| Done | 4 |
| In progress | 0 |
| Remaining | 12 |
| **Total steps** | **16** (0–15) |

Legend: ☐ not started · ◐ in progress · ✅ done · ⏸ skipped / deferred

---

## Steps

| Status | Step | Title | Notes |
|--------|------|--------|-------|
| ✅ | 0 | Setup & mindset | Mammouth key verified |
| ✅ | 1 | Design document | Defaults confirmed |
| ✅ | 2 | Project skeleton + CLAUDE.md | Package layout ready |
| ✅ | 3 | Hello LLM (Mammouth + pinned model) | `scripts/hello.py` OK |
| ✅ | 4 | Prompt craft: daily agenda | Fixtures + prompts + CLI + code grader |
| ☐ | 5 | Eval suite | Dataset + graders + baseline |
| ☐ | 6 | Tools: read calendar + tasks | Mock tools + schemas |
| ☐ | 7 | Agent loop | Agenda via tool loop |
| ☐ | 8 | Email summarize + injection hygiene | Untrusted mail fixtures |
| ☐ | 9 | Reminders + memory scope | Stateless + small dismiss file |
| ☐ | 10 | Organize calendar + schedule (HITL) | Writes only after approval |
| ☐ | 11 | Streaming + context budget | Optional; prune bodies |
| ☐ | 12 | Failure handling + instrumentation | Retries, `is_error`, metrics |
| ☐ | 13 | Claude Code permissions, hooks, skills | Deny `.env`, audit, skill |
| ☐ | 14 | Live integrations (optional) | IMAP read-only, then MCP/calendar |
| ☐ | 15 | Production gate + package for reuse | Ship checklist + accelerator docs |

---

## Capabilities (product)

| Status | Capability | Unlocks at |
|--------|------------|------------|
| ◐ | Prepare daily agenda | Steps 4–7 (prompt path done; tools/loop next) |
| ☐ | Remind about important tasks | Step 9 |
| ☐ | Read and summarize emails | Step 8 |
| ☐ | Organize calendar | Step 10 |
| ☐ | Schedule meetings (with HITL) | Step 10 |

---

## Current focus

**Working on:** _(none)_

**Blocked by:** _(none)_

**Next up:** **Step 5 — Eval suite** (freeze “done” before more features)

---

## Session log

| Date | What you did | Step(s) advanced |
|------|----------------|------------------|
| 2026-11-24 | Completed DESIGN.md | Step 1 ✅ |
| 2026-11-25 | Skeleton, CLAUDE.md, env example | Step 2 ✅ |
| 2026-11-25 | Mammouth client + hello | Steps 0+3 ✅ |
| 2026-11-25 | Agenda prompts, fixtures, CLI, validation | Step 4 ✅ |

---

## How to update this file

1. Change `☐` → `◐` when you start a step, then `✅` when its *Done when* checklist in `LEARNING_PATH.md` passes.
2. Bump the **Overall** counts.
3. Set **Current focus** / **Next up**.
4. Append one row to **Session log**.
