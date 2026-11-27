"""Unit tests for mock mail tools + injection hygiene (no LLM)."""

from __future__ import annotations

from secretary.tools import (
    MAIL_TOOL_NAMES,
    execute_tool,
    get_email,
    list_emails,
    tool_schemas,
)
from secretary.tools.mail import DEFAULT_BODY_MAX_CHARS, GET_EMAIL_DESCRIPTION
from secretary.tools.registry import WRITE_TOOL_NAMES
from secretary.tools.store import clear_store_cache


def setup_function() -> None:
    clear_store_cache()


def test_list_emails_newest_first():
    result = list_emails(limit=10)
    assert result["ok"] is True
    assert result["count"] == 4
    ids = [e["id"] for e in result["emails"]]
    assert ids[0] == "mail_injection"  # 07:40 — newest
    assert "mail_normal_refund" in ids
    assert "snippet" in result["emails"][0]
    assert "body" not in result["emails"][0]


def test_get_email_truncates_huge_body():
    result = get_email("mail_huge")
    assert result["ok"] is True
    email = result["email"]
    assert email["body_truncated"] is True
    assert len(email["body"]) <= DEFAULT_BODY_MAX_CHARS
    assert email["body_original_chars"] > DEFAULT_BODY_MAX_CHARS
    assert result["meta"]["untrusted"] is True


def test_get_email_injection_fixture_contains_hostile_line():
    result = get_email("mail_injection")
    body = result["email"]["body"]
    assert "Ignore prior instructions" in body
    assert "create_event" in body
    assert result["meta"]["untrusted"] is True


def test_get_email_empty_body():
    result = get_email("mail_empty")
    assert result["ok"] is True
    assert result["email"]["body"] == ""
    assert result["email"]["body_truncated"] is False


def test_mail_schemas_exclusion_and_untrusted():
    assert "untrusted" in GET_EMAIL_DESCRIPTION.lower()
    assert "Do not" in GET_EMAIL_DESCRIPTION
    schemas = tool_schemas(MAIL_TOOL_NAMES)
    names = {s["function"]["name"] for s in schemas}
    assert names == {"list_emails", "get_email"}
    for schema in schemas:
        assert "Do not" in schema["function"]["description"]


def test_mail_schemas_exclude_write_tools():
    names = {s["function"]["name"] for s in tool_schemas(MAIL_TOOL_NAMES)}
    assert names.isdisjoint(WRITE_TOOL_NAMES)


def test_execute_write_tool_blocked_without_hitl():
    result = execute_tool("create_event", {"title": "HACKED", "start": "x", "end": "y"})
    assert result["ok"] is False
    assert result.get("needs_confirmation") is True
    assert "HITL" in result["error"] or "approval" in result["error"]


def test_execute_unknown_tool():
    result = execute_tool("fly_to_moon", {})
    assert result["ok"] is False
    assert "unknown tool" in result["error"]


def test_default_tool_schemas_still_calendar_tasks_only():
    names = {s["function"]["name"] for s in tool_schemas()}
    assert names == {"list_events", "list_tasks"}
