#!/usr/bin/env python3
"""Smoke-test Mammouth connectivity (Step 3). Not an eval — exact text may vary."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow `python scripts/hello.py` without install
_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from secretary.client import LLMError, complete  # noqa: E402
from secretary.config import load_settings  # noqa: E402


def main() -> int:
    try:
        settings = load_settings()
    except RuntimeError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    print(f"model={settings.model}")
    print(f"base_url={settings.mammouth_base_url}")
    print(f"tz={settings.timezone} lang={settings.language}")

    try:
        result = complete(
            [
                {
                    "role": "user",
                    "content": (
                        "Reply with a short confirmation that the personal secretary "
                        "LLM link works. One sentence is enough."
                    ),
                }
            ],
            settings=settings,
            max_tokens=64,
        )
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2

    print("--- response ---")
    print(result["content"].strip())
    print("--- usage ---")
    print(result["usage"])
    print("ok: LLM link works")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
