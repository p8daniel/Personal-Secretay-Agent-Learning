---
name: morning-brief
description: >-
  Run the morning brief workflow: daily agenda + reminders + email summary.
  Use when the user asks for a morning brief, start-of-day pack, or
  "quoi faire aujourd'hui".
---

# Skill: morning-brief (Step 13 — on-demand)

**Learn (Phase H / I):** keep always-on rules short (`CLAUDE.md`). Skills load
only when needed — they are not dumped into every turn.

## Paths

Use **repo-relative** paths from `agent_demo/` (never absolute `/Users/...`).

## Steps

```bash
# From agent_demo/
source .venv/bin/activate
DATE="${DATE:-2026-11-25}"

python -m secretary agenda --date "$DATE" --mode workflow
python -m secretary remind --date "$DATE"
python -m secretary mail --limit 5 --mode workflow
```

Combine the three JSON outputs for the user.

## Afterward

- Do **not** keep raw email bodies in follow-up context — mail `tldr` only.
- Respect dismissals: `python -m secretary remind --list-dismissed`.
- Do not run `--approve` calendar writes as part of the morning brief.
