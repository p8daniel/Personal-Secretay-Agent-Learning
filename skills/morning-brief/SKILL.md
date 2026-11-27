# Skill: morning-brief (Step 9 — on-demand)

**Learn (Phase H):** keep always-on rules short (`CLAUDE.md`). Put multi-step
workflows in a skill so instructions load only when needed — they do not sit
in every prompt forever.

## When to use

User asks for a morning brief / “quoi faire aujourd’hui” / start-of-day pack.

## Steps (fixtures / local CLI)

```bash
cd agent_demo && source .venv/bin/activate
python -m secretary agenda --date YYYY-MM-DD --mode workflow
python -m secretary remind --date YYYY-MM-DD
python -m secretary mail --limit 5 --mode workflow
```

Combine the three JSON outputs for the user. Do **not** dump full email bodies
into follow-up context after summarizing — keep the mail `tldr` only.

## Memory

Respect `data/memory.json` dismissals (`secretary remind --list-dismissed`).
Do not re-remind dismissed task ids. Do not store chat transcripts in memory.
