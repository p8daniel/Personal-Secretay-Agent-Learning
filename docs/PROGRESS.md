# Personal Secretary — Progress

Single place to see **done** vs **still to do**.  
Update checkboxes as you finish work. Details live in [`LEARNING_PATH.md`](LEARNING_PATH.md) and [`DESIGN.md`](DESIGN.md).

**Last updated:** 2026-11-28

---

## Overall

| | Count |
|--|------:|
| Done | 14 |
| In progress | 0 |
| Remaining | 1 (optional) |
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
| ✅ | 4 | Prompt craft: daily agenda | Fixtures + prompts + CLI |
| ✅ | 5 | Eval suite | Baseline 10.0/10 |
| ✅ | 6 | Tools: read calendar + tasks | Mock tools + schemas |
| ✅ | 7 | Agent loop | workflow + agent modes; eval still 10.0/10 |
| ✅ | 8 | Email summarize + injection hygiene | Fixtures + mail CLI + mail eval |
| ✅ | 9 | Reminders + memory scope | `data/memory.json` ids only + skill |
| ✅ | 10 | Organize calendar + schedule (HITL) | Propose → approve → apply |
| ✅ | 11 | Streaming + context budget | Assembler + compact/prune |
| ✅ | 12 | Failure handling + instrumentation | Retries, `is_error`, metrics |
| ✅ | 13 | Claude Code permissions, hooks, skills | Deny `.env`, audit, skill |
| ⏸ | 14 | Live integrations (optional) | Deferred — fixtures path is the ship default |
| ✅ | 15 | Production gate + package for reuse | Ship checklist + accelerator docs |

---

## Capabilities (product)

| Status | Capability | Unlocks at |
|--------|------------|------------|
| ✅ | Prepare daily agenda | Steps 4–7 done (prompt, eval, tools, loop) |
| ✅ | Remind about important tasks | Step 9 |
| ✅ | Read and summarize emails | Step 8 |
| ✅ | Organize calendar | Step 10 |
| ✅ | Schedule meetings (with HITL) | Step 10 |

---

## Current focus

**Working on:** _(none)_

**Blocked by:** _(none)_

**Next up:** _(learning path complete for fixtures v1)_ — optional **Step 14** later

---

## Session log

| Date | What you did | Step(s) advanced |
|------|----------------|------------------|
| 2026-11-24 | Completed DESIGN.md | Step 1 ✅ |
| 2026-11-25 | Skeleton, CLAUDE.md, env example | Step 2 ✅ |
| 2026-11-25 | Mammouth client + hello | Steps 0+3 ✅ |
| 2026-11-25 | Agenda prompts, fixtures, CLI | Step 4 ✅ |
| 2026-11-26 | Eval dataset + graders + baseline 10/10 | Step 5 ✅ |
| 2026-11-26 | Mock calendar/task tools | Step 6 ✅ |
| 2026-11-26 | Workflow + agent tool loops; eval held 10/10 | Step 7 ✅ |
| 2026-11-27 | Mail tools, untrusted prompt, CLI `mail`, mail eval | Step 8 ✅ |
| 2026-11-27 | Reminders + dismiss memory + morning-brief skill | Step 9 ✅ |
| 2026-11-27 | HITL writes, propose-schedule / organize, proposals eval | Step 10 ✅ |
| 2026-11-27 | Stream assembler, fat tools, compact/prune policy | Step 11 ✅ |
| 2026-11-28 | Retries vs terminal, tool `is_error`, metrics lines | Step 12 ✅ |
| 2026-11-28 | Deny `.env` + hooks + morning-brief skill; 72 tests | Step 13 ✅ |
| 2026-11-28 | SHIP_CHECKLIST + accelerator; env knobs; baseline pins | Step 15 ✅ (14 ⏸) |
