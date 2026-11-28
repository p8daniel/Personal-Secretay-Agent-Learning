# Secrets & HITL (path-specific rules)

**Learn:** keep `CLAUDE.md` short; put durable path rules here so they load for this project without bloating always-on context.

## Secrets

- Never read, edit, or print `.env`, `.env.*`, `credentials.json`, or IMAP passwords.
- Prefer env vars already loaded by the process; do not paste keys into chat.
- Deny is enforced in `.claude/settings.json` + `PreToolUse` hook `deny_secrets.py`.

## HITL writes

- Calendar write tools (`create_event`, `update_event`, `delete_event`) require explicit approval (`--approve` / `--approve-id` / `--interactive`).
- Do not auto-apply proposals. Default is proposal-only JSON.
- Write attempts are audited to `data/audit.log` via `PostToolUse` hook.

## Fixtures first

- Prefer `fixtures/` until DESIGN enables live backends.
- Do not mutate fixture JSON; mutations go to `data/calendar_mutations.json`.
