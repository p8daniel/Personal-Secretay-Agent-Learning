# Personal Secretary — Progress

Single place to see **done** vs **still to do**.  
Update checkboxes as you finish work. Details live in [`LEARNING_PATH.md`](LEARNING_PATH.md) and [`DESIGN.md`](DESIGN.md).

**Last updated:** 2026-11-24

---

## Overall

| | Count |
|--|------:|
| Done | 1 |
| In progress | 0 |
| Remaining | 15 |
| **Total steps** | **16** (0–15) |

Legend: ☐ not started · ◐ in progress · ✅ done · ⏸ skipped / deferred

---

## Steps

| Status | Step | Title | Notes |
|--------|------|--------|-------|
| ☐ | 0 | Setup & mindset | Decide API key: set `MAMMOUTH_API_KEY` (fixtures-first already chosen in DESIGN) |
| ✅ | 1 | Design document | [`DESIGN.md`](DESIGN.md) filled — ready for Step 2 |
| ☐ | 2 | Project skeleton + CLAUDE.md | Folders, `.gitignore`, short CLAUDE.md |
| ☐ | 3 | Hello LLM (Mammouth + pinned model) | `client.py`, smoke script |
| ☐ | 4 | Prompt craft: daily agenda | Structured agenda from fixtures |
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
| ☐ | Prepare daily agenda | Steps 4–7 |
| ☐ | Remind about important tasks | Step 9 |
| ☐ | Read and summarize emails | Step 8 |
| ☐ | Organize calendar | Step 10 |
| ☐ | Schedule meetings (with HITL) | Step 10 |

---

## Current focus

**Working on:** _(none)_

**Blocked by:** _(optional)_ Confirm open questions in DESIGN §9 (language, work hours, mailbox)

**Next up:** Step 0 (API key) if not done, then **Step 2 — Project skeleton + CLAUDE.md**

---

## Session log

| Date | What you did | Step(s) advanced |
|------|----------------|------------------|
| 2026-11-24 | Completed DESIGN.md (schemas, failures, budget, trust, Mammouth/IMAP decisions) | Step 1 ✅ |

---

## How to update this file

1. Change `☐` → `◐` when you start a step, then `✅` when its *Done when* checklist in `LEARNING_PATH.md` passes.
2. Bump the **Overall** counts.
3. Set **Current focus** / **Next up**.
4. Append one row to **Session log**.

Optional: mark Step 14 `⏸` if you stay on fixtures only.
