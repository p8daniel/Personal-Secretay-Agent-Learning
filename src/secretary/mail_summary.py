"""Email summarize: validate + LLM call from fetched messages (Step 8)."""

from __future__ import annotations

import re
from typing import Any

from secretary.agenda import AgendaValidationError, extract_json_object
from secretary.client import LLMError, complete
from secretary.config import Settings, load_settings
from secretary.prompts import build_mail_messages

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class MailValidationError(ValueError):
    """Mail summary JSON failed the code grader."""


def validate_mail_summary(
    summary: dict[str, Any],
    *,
    expected_ids: list[str] | None = None,
) -> list[str]:
    """
    Code-grade mail summary. Returns error strings (empty = pass).

    Learn: grade STRUCTURE + ids — not prose quality of tldr.
    Faithfulness / "good writing" would need an LLM-as-judge later.
    """
    errors: list[str] = []
    if "emails" not in summary:
        return ["missing field: emails"]
    if not isinstance(summary["emails"], list):
        return ["emails must be an array"]

    # --- Learn: required fields from DESIGN §1.2 ---
    seen: set[str] = set()
    for i, item in enumerate(summary["emails"]):
        prefix = f"emails[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for field in ("id", "subject", "from", "tldr"):
            val = item.get(field)
            if not isinstance(val, str) or (field == "id" and not val.strip()):
                errors.append(f"{prefix}.{field} missing or invalid")
            elif field == "tldr" and not isinstance(val, str):
                errors.append(f"{prefix}.tldr must be a string")

        if not isinstance(item.get("action_items"), list):
            errors.append(f"{prefix}.action_items must be an array")
        else:
            for j, action in enumerate(item["action_items"]):
                if not isinstance(action, str):
                    errors.append(f"{prefix}.action_items[{j}] must be a string")

        # --- Learn: deadline null OR YYYY-MM-DD — never invent formats ---
        deadline = item.get("deadline", None)
        if deadline is not None:
            if not isinstance(deadline, str) or not _DATE_RE.fullmatch(deadline):
                errors.append(f"{prefix}.deadline must be YYYY-MM-DD or null")

        if not isinstance(item.get("risk_flags"), list):
            errors.append(f"{prefix}.risk_flags must be an array")
        else:
            for j, flag in enumerate(item["risk_flags"]):
                if not isinstance(flag, str):
                    errors.append(f"{prefix}.risk_flags[{j}] must be a string")

        eid = item.get("id")
        if isinstance(eid, str):
            if eid in seen:
                errors.append(f"duplicate email id: {eid!r}")
            seen.add(eid)

    # --- Learn: ids must stay grounded in input (no invented messages) ---
    if expected_ids is not None:
        expected = set(expected_ids)
        if seen != expected:
            missing = sorted(expected - seen)
            extra = sorted(seen - expected)
            if missing:
                errors.append(f"missing email ids: {missing}")
            if extra:
                errors.append(f"unexpected email ids: {extra}")

    return errors


def generate_mail_summary(
    emails: list[dict[str, Any]],
    *,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Call the LLM and return a validated mail summary (no tools)."""
    cfg = settings or load_settings()
    # --- Learn: system + few-shot + <emails> XML (untrusted data inside tags) ---
    messages = build_mail_messages(emails, language=cfg.language)
    expected_ids = [str(e.get("id")) for e in emails if e.get("id") is not None]

    # --- Learn: no tools on this call — summarize only ---
    try:
        result = complete(
            messages,
            settings=cfg,
            max_tokens=2048,
            response_format={"type": "json_object"},
        )
    except LLMError:
        # Some gateways reject response_format; retry without it.
        result = complete(messages, settings=cfg, max_tokens=2048)

    summary = extract_json_object(result["content"])
    # --- Learn: always code-validate before returning to CLI/evals ---
    errors = validate_mail_summary(summary, expected_ids=expected_ids)
    if errors:
        raise MailValidationError("; ".join(errors))

    return {
        "summary": summary,
        "usage": result["usage"],
        "model": result["model"],
        "raw_content": result["content"],
    }


# Re-export extract helper name used by evals that already import AgendaValidationError
# for JSON parse failures on mail too.
MailParseError = AgendaValidationError
