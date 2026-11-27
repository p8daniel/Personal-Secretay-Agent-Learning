# Agenda eval baseline

Frozen after Learning Path **Step 5**.

| Field | Value |
|-------|--------|
| Date | 2026-11-26 |
| Model | `claude-sonnet-5-5` (pinned via `SECRETARY_MODEL`) |
| Provider | Mammouth `https://api.mammouth.ai/v1` |
| Dataset | `evals/dataset.json` v1 — **8** agenda cases |
| Grader | Code only (`evals/graders.py`) — no LLM-as-judge yet |
| **Average score** | **10.0 / 10** |
| Soft gate | average ≥ 7.0 (exit code 2 if below) |

## Per-case (baseline run)

| Case | Score |
|------|------:|
| agenda_busy_day | 10.0 |
| agenda_empty_day | 10.0 |
| agenda_overlap | 10.0 |
| agenda_task_no_due | 10.0 |
| agenda_long_title | 10.0 |
| agenda_priority_vs_load | 10.0 |
| agenda_done_tasks_ignored | 10.0 |
| agenda_single_focus | 10.0 |

## How to re-run

```bash
cd agent_demo
source .venv/bin/activate   # or parent ../.venv after pip install -e ".[dev]"
python -m evals.run_eval
python -m evals.run_eval --case agenda_overlap
python -m evals.run_eval --json
```

## Promotion rule

Before changing prompts, model, or tools that affect agenda:

1. Run `python -m evals.run_eval`
2. Compare average (and failing cases) to this baseline
3. Keep the change only if the score holds or improves, or document an intentional baseline update here

## Re-checks

| Date | Change | Average |
|------|--------|--------:|
| 2026-11-26 | After Step 7 (client tool_calls + loop; eval still uses direct prompt path) | 10.0 |
