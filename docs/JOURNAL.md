# Learning journal

Short notes after each session.

| Date | Lesson |
|------|--------|
| 2026-11-24 | Step 1: design before code — schemas, HITL, Mammouth, fixtures-first. |
| 2026-11-25 | Step 2: lean CLAUDE.md + skeleton; secrets only via `.env` (gitignored). |
| 2026-11-25 | Step 3: Mammouth `/chat/completions` works; pin `claude-sonnet-5-5`; measure usage from day one. |
| 2026-11-25 | Step 4: system + XML + few-shot + JSON constraint; code-grade schema — conflict in fixture surfaced correctly. |
| 2026-11-26 | Step 5: 8 agenda cases, code graders only; baseline 10.0/10 — “done” is now a score, not a vibe. |
| 2026-11-26 | Step 6: tool descriptions need when-not-to-use; verbose mock payloads (~4k events JSON) set up context pressure later. |
| 2026-11-26 | Step 7: workflow = deterministic tools then summarize; agent = tool_calls loop with max 8 iters; compact results before re-injecting. Eval still 10/10. |
| 2026-11-27 | Step 8: email bodies = untrusted XML data; truncate in `get_email`; write tools not registered; injection fixture must flag risk + never call writes. |
| 2026-11-27 | Step 9: memory scope = dismissed task ids only in `data/memory.json`; filter before LLM; skill loads morning-brief on demand (not always-on). |
| 2026-11-27 | Step 10: propose JSON with needs_confirmation=true; writes only via execute_tool(approved=True) after HITL; fixtures never mutated (overlay). |
| 2026-11-27 | Step 11: stream = buffer then commit (discard on interrupt); fat tools + compact every turn; prune email bodies after summarize; max 8 turns. |
| 2026-11-28 | Step 12: classify 429/5xx vs 401/400; backoff + Retry-After; tool `is_error`; metrics line = tokens + latency + error; simulated 429 recovers. |
| 2026-11-28 | Step 13: deny + PreToolUse exit 2 + PostToolUse audit; short CLAUDE.md + `.claude/rules/`; skills on-demand (no `/Users/...` paths). |
| 2026-11-28 | Step 15: ship gate honest (MCP deferred); accelerator knobs (TZ/hours/model/HITL); rollback pin = live pin until a second model is graded. |
