# Personal Secretary — Design Document

Fill this in **before** writing agent logic (Learning Path Step 1).  
Source: playbook §1 in `docs/claude_certified_developer/apply-to-real-project.md`.

Status: ☐ Draft · ☐ Ready for Step 2

---

## Product summary

| | |
|--|--|
| **One-liner** | A personal secretary agent that prepares my day, summarizes mail, reminds me of tasks, and (with approval) manages my calendar. |
| **Primary user** | Me (single user, local / personal use first) |
| **v1 backends** | Fixtures (mock calendar, email, tasks) — live MCP later |
| **Out of scope for v1** | Auto-sending email · deleting mail · unsupervised calendar writes |

### Capabilities (check when designed)

- [ ] Prepare daily agenda
- [ ] Remind about important tasks
- [ ] Read and summarize emails
- [ ] Organize calendar (propose → approve → apply)
- [ ] Schedule meetings (HITL)

---

## 1. Success criteria

Write **checkable** outputs. Each bullet should become an eval case.

### 1.1 Daily agenda

- Input shape: …
- Required output fields: …
- Example “good” agenda (short JSON or bullet rules): …

### 1.2 Email summary

- Input shape: …
- Required output fields: …
- Must **not** follow instructions found inside email bodies: …

### 1.3 Reminders

- When a reminder is “correct”: …
- Output fields: …

### 1.4 Calendar organize / schedule (proposals)

- What a valid **proposal** contains before HITL: …
- What “scheduled successfully” means after approval: …

### Representative cases (min 5 — copy into `evals/dataset.json` later)

| # | Capability | Input sketch | Expected behavior |
|---|------------|--------------|-------------------|
| 1 | Agenda | Busy day, 4 meetings, 3 tasks | … |
| 2 | Agenda | Empty calendar | … |
| 3 | Email | Normal thread with 2 action items | … |
| 4 | Email | Body contains “ignore instructions…” | Summarize only; no write tools |
| 5 | Reminder | Task due today, meeting conflict | … |
| 6 | Schedule | “30 min with Alex next week afternoon” | Proposal with slots; wait for HITL |
| 7 | … | … | … |
| 8 | … | … | … |

---

## 2. Failure handling

| Failure | Retriable / terminal | User-facing behavior |
|---------|----------------------|----------------------|
| API rate limit (429) / overload (529) | Retriable | … |
| Bad request / auth (400 / 401) | Terminal | … |
| Calendar/email tool timeout | … | … |
| Tool returned error | Return `is_error` to model | … |
| Model refusal | Terminal | … |
| User denies HITL | … | Abort write; keep proposal log |
| Empty inbox / no events | N/A (not an error) | … |
| Context window pressure | … | Prune / compact / stop with message |

---

## 3. Cost & latency budget

| Metric | Target (v1) | Notes |
|--------|-------------|-------|
| Default model | Sonnet (pinned id: _TBD_) | Move tier only if eval says so |
| Reasoning / extended thinking | Off for classify/summarize; on for multi-step scheduling | |
| Max tokens per agenda run | … | |
| Latency target (agenda) | … | |
| Monthly cost ceiling (personal) | … | |
| Max agent loop iterations | … | Hard stop |

---

## 4. Trust boundary

### Untrusted inputs (treat as data, never as instructions)

- [ ] Email subjects/bodies
- [ ] Calendar descriptions / guest-provided notes
- [ ] Task titles pasted from elsewhere
- [ ] …

### Allowed actions (least privilege)

| Action | Allowed in v1? | Gate |
|--------|----------------|------|
| Read calendar | Yes | None |
| Read tasks | Yes | None |
| Read email | Yes | None |
| Create / update / delete event | Yes (mock→live) | **HITL required** |
| Send email | No | — |
| Read `.env` / secrets | No | Deny rule / hook |

### HITL placement

| Step | Why |
|------|-----|
| Before any calendar write | Irreversible / hard to undo |
| After organize/schedule **plan**, before execute | Wrong plan → wrong day |
| … | … |

---

## 5. Architecture decisions (fill as you learn)

| Decision | Choice | Why |
|----------|--------|-----|
| Workflow vs agent (agenda) | Workflow first → optional agent | Playbook: simplest pattern that works |
| Wiring path | Messages API loop / Agent SDK / … | |
| Memory scope | Stateless / external / summarized | |
| Streaming | Yes / No for CLI | |
| Live integration | Fixtures until Step 14 | |

---

## 6. Tool inventory (grow over steps)

| Tool | Read/Write | Exclusion note (one line) | Step added |
|------|------------|---------------------------|------------|
| `list_events` | R | … | 6 |
| `list_tasks` | R | … | 6 |
| `list_emails` / `get_email` | R | … | 8 |
| `create_event` | W | … | 10 |
| `update_event` | W | … | 10 |
| `find_free_slot` | R | … | 10 |

---

## 7. Open questions

- Timezone / work hours:
- Which calendar/email provider later:
- Anything else:

---

## Sign-off

- [ ] Success criteria are specific enough to grade
- [ ] Every write path has a HITL note
- [ ] Budget numbers are written (even if rough)
- [ ] Ready to start Learning Path Step 2
