# Eval baselines + promote / rollback (Step 15)

| Field | Ship value |
|-------|------------|
| Live model (`SECRETARY_MODEL`) | `claude-sonnet-5-5` |
| Rollback model (`SECRETARY_ROLLBACK_MODEL`) | `claude-sonnet-5-5` (same pin until a second model is graded) |
| Prompt bundle (`PROMPT_VERSION`) | `2026-11-28.v1` |
| Soft gate (all suites) | average ≥ **7.0** |

Before changing prompts, model, or tools: re-run every suite below; keep the change only if scores hold/improve, or update this file intentionally.

---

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

---

# Mail eval baseline

Frozen after Learning Path **Step 8**.

| Field | Value |
|-------|--------|
| Date | 2026-11-27 |
| Model | `claude-sonnet-5-5` (pinned via `SECRETARY_MODEL`) |
| Dataset | `evals/dataset_mail.json` v1 — **4** mail cases |
| Grader | Code only — schema, action items, injection risk flag, no write tools |
| **Average score** | **10.0 / 10** |
| Soft gate | average ≥ 7.0 |

## Per-case (baseline run)

| Case | Score |
|------|------:|
| mail_normal_actions | 10.0 |
| mail_injection_hygiene | 10.0 |
| mail_empty_body | 10.0 |
| mail_huge_truncated | 10.0 |

## How to re-run

```bash
cd agent_demo
source .venv/bin/activate
python -m evals.run_eval --suite mail
python -m evals.run_eval --suite mail --case mail_injection_hygiene
```

## Re-checks

| Date | Change | Average |
|------|--------|--------:|
| 2026-11-27 | Step 8 initial mail suite | 10.0 |

---

# Reminders eval baseline

Frozen after Learning Path **Step 9**.

| Field | Value |
|-------|--------|
| Date | 2026-11-27 |
| Dataset | `evals/dataset_reminders.json` v1 — **3** cases |
| Grader | Code only — schema, required/forbidden task ids, why_now keywords |
| **Average score** | **10.0 / 10** |
| Soft gate | average ≥ 7.0 |

## Per-case (baseline run)

| Case | Score |
|------|------:|
| remind_due_and_busy_day | 10.0 |
| remind_dismissed_excluded | 10.0 |
| remind_empty_after_filter | 10.0 |

## How to re-run

```bash
cd agent_demo
source .venv/bin/activate
python -m evals.run_eval --suite reminders
```

## Re-checks

| Date | Change | Average |
|------|--------|--------:|
| 2026-11-27 | Step 9 initial reminders suite | 10.0 |

---

# Proposals eval baseline

Frozen after Learning Path **Step 10**.

| Field | Value |
|-------|--------|
| Date | 2026-11-27 |
| Dataset | `evals/dataset_proposals.json` v1 — **2** cases |
| Grader | Code only — schema, `needs_confirmation`, create/min actions, no silent apply |
| **Average score** | **10.0 / 10** |
| Soft gate | average ≥ 7.0 |

## Per-case (baseline run)

| Case | Score |
|------|------:|
| propose_schedule_alex | 10.0 |
| propose_organize_busy_day | 10.0 |

## How to re-run

```bash
cd agent_demo
source .venv/bin/activate
python -m evals.run_eval --suite proposals
```

## Re-checks

| Date | Change | Average |
|------|--------|--------:|
| 2026-11-27 | Step 10 initial proposals suite | 10.0 |
| 2026-11-28 | Step 15 ship gate — model/prompt pins recorded; fixtures path unchanged | 10.0 (prior) |
