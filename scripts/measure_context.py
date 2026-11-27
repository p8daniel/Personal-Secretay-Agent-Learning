#!/usr/bin/env python3
"""Measure fat tool payloads vs compacted sizes (Step 11)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from secretary.context_budget import measure_tool_payload  # noqa: E402
from secretary.tools.calendar import list_events  # noqa: E402
from secretary.tools.mail import get_email, list_emails  # noqa: E402
from secretary.tools.tasks import list_tasks  # noqa: E402


def main() -> int:
    rows = [
        measure_tool_payload(list_events("2026-11-25")),
        measure_tool_payload(list_tasks("open")),
        measure_tool_payload(list_emails(10)),
        measure_tool_payload(get_email("mail_huge")),
    ]
    print(json.dumps({"measurements": rows}, ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    for row in rows:
        print(
            f"{row['tool']}: raw≈{row['raw_approx_tokens']} tok → "
            f"compact≈{row['compact_approx_tokens']} tok "
            f"(save {row['savings_ratio']:.0%})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
