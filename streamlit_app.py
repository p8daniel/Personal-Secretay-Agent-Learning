"""
Secretary Streamlit console — same jobs / HITL / metrics as the React UI.

Run (from agent_demo/):
  source .venv/bin/activate
  pip install -e ".[ui]"
  streamlit run streamlit_app.py --server.address 127.0.0.1
"""

from __future__ import annotations

import json
from dataclasses import asdict

import streamlit as st

from secretary.config import PROMPT_VERSION, hitl_required, load_settings, project_root
from secretary.loop import (
    generate_agenda_for_date,
    generate_reminders_for_date,
    propose_calendar_change,
    summarize_mailbox,
)
from secretary.memory import load_memory
from secretary.metrics import STORE

st.set_page_config(page_title="Secretary", layout="wide")


def _audit_lines(limit: int = 50) -> list[object]:
    path = project_root() / "data" / "audit.log"
    if not path.exists():
        return []
    out: list[object] = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"raw": line})
    return out


def _health_caption() -> str:
    try:
        cfg = load_settings()
        return (
            f"{cfg.model} · {cfg.timezone} · HITL "
            f"{'on' if cfg.hitl_required else 'off'} · prompt {cfg.prompt_version}"
        )
    except RuntimeError as exc:
        return f"Settings issue: {exc} (prompt {PROMPT_VERSION})"


st.title("Secretary")
st.caption(_health_caption())
st.write(
    "Fixture-backed local console. Calendar writes need an explicit approve "
    "(same rule as CLI `--approve` / React HITL)."
)

if "result" not in st.session_state:
    st.session_state.result = None
if "pending_hitl" not in st.session_state:
    st.session_state.pending_hitl = None

tab_run, tab_monitor = st.tabs(["Run", "Monitor"])

with tab_run:
    c1, c2 = st.columns(2)
    with c1:
        date_str = st.text_input("Job date (YYYY-MM-DD)", value="2026-11-25")
    with c2:
        mode = st.selectbox("Mode", ["workflow", "agent"], index=0)

    b1, b2, b3, b4 = st.columns(4)
    run_agenda = b1.button("Agenda", use_container_width=True)
    run_mail = b2.button("Mail", use_container_width=True)
    run_remind = b3.button("Remind", use_container_width=True)
    run_organize = b4.button("Organize", use_container_width=True)

    st.subheader("Propose schedule")
    pcol1, pcol2 = st.columns([3, 1])
    with pcol1:
        propose_text = st.text_input(
            "Request",
            value="30 min with Alex on 2026-12-01 afternoon",
        )
    with pcol2:
        propose_date = st.text_input("On date", value="2026-12-01")
    run_propose = st.button("Propose (no write)", type="primary")

    def _set_result(payload: object) -> None:
        st.session_state.result = payload

    try:
        if run_agenda:
            st.session_state.pending_hitl = None
            with st.spinner("Agenda…"):
                _set_result(generate_agenda_for_date(date_str, mode=mode))  # type: ignore[arg-type]
        if run_mail:
            st.session_state.pending_hitl = None
            with st.spinner("Mail…"):
                _set_result(summarize_mailbox(limit=5, mode=mode))  # type: ignore[arg-type]
        if run_remind:
            st.session_state.pending_hitl = None
            with st.spinner("Remind…"):
                _set_result(generate_reminders_for_date(date_str))
        if run_organize:
            with st.spinner("Organize (proposal only)…"):
                out = propose_calendar_change(
                    intent="organize",
                    user_request=f"Propose a light reorganization for {date_str}.",
                    date=date_str,
                    apply=False,
                    approve_all=False,
                )
                _set_result(out)
                st.session_state.pending_hitl = {
                    "kind": "organize",
                    "date": date_str,
                    "request": f"Propose a light reorganization for {date_str}.",
                    "proposal": out.get("proposal"),
                }
        if run_propose:
            with st.spinner("Propose (no write)…"):
                out = propose_calendar_change(
                    intent="schedule",
                    user_request=propose_text,
                    date=propose_date,
                    apply=False,
                    approve_all=False,
                )
                _set_result(out)
                st.session_state.pending_hitl = {
                    "kind": "propose",
                    "date": propose_date,
                    "request": propose_text,
                    "proposal": out.get("proposal"),
                }
    except Exception as exc:  # noqa: BLE001 — show in UI
        st.error(str(exc))

    pending = st.session_state.pending_hitl
    if pending:
        st.warning("HITL — review proposal before apply")
        st.json(pending.get("proposal"))
        a1, a2 = st.columns(2)
        if a1.button("Approve & apply", type="primary"):
            try:
                with st.spinner("Applying with HITL approve…"):
                    out = propose_calendar_change(
                        intent="schedule" if pending["kind"] == "propose" else "organize",
                        user_request=pending["request"],
                        date=pending["date"],
                        apply=True,
                        approve_all=True,
                    )
                    _set_result(out)
                    st.session_state.pending_hitl = None
                    st.success("Apply finished (see result below).")
                    st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
        if a2.button("Dismiss proposal"):
            st.session_state.pending_hitl = None
            st.rerun()

    if st.session_state.result is not None:
        st.subheader("Result")
        st.json(st.session_state.result)

with tab_monitor:
    m1, m2, m3, m4 = st.columns(4)
    summary = STORE.summary()
    m1.metric("Calls", summary["calls"])
    m2.metric("Errors", summary["errors"])
    m3.metric("Avg latency ms", summary["avg_latency_ms"])
    m4.metric("Tokens", summary["total_tokens"])

    c1, c2 = st.columns(2)
    if c1.button("Refresh metrics"):
        st.rerun()
    if c2.button("Clear metrics"):
        STORE.clear()
        st.rerun()

    st.subheader("Recent calls")
    recent = [asdict(r) for r in STORE.recent(40)]
    if recent:
        st.dataframe(list(reversed(recent)), use_container_width=True)
    else:
        st.caption("No calls yet in this Streamlit process.")

    st.subheader("Audit log (data/audit.log)")
    st.json(_audit_lines(30))

    st.subheader("Dismissed reminders")
    mem = load_memory()
    ids = mem.get("dismissed_reminder_task_ids") or []
    st.write(", ".join(ids) if ids else "None")
    st.caption(f"HITL required (env): {hitl_required()}")
