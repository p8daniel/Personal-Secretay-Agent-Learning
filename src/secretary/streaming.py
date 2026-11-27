"""Streaming response assembly — Step 11 / Phase E."""

from __future__ import annotations

from typing import Any


class StreamInterrupted(RuntimeError):
    """Stream ended before a clean finish — partial must NOT enter history."""


class StreamAssembler:
    """
    Assemble OpenAI-style chat.completion.chunk deltas into one assistant message.

    Learn:
    - Buffer tokens while streaming (for UX).
    - Commit to conversation history ONLY after a clean finish (message_stop /
      finish_reason / stream [DONE]).
    - On interrupt/error: discard() — never append a partial assistant turn.
    """

    def __init__(self) -> None:
        self._content_parts: list[str] = []
        self._tool_calls: dict[int, dict[str, Any]] = {}
        self._role: str = "assistant"
        self._finish_reason: str | None = None
        self._model: str | None = None
        self._usage: dict[str, Any] = {}
        self._committed = False
        self._discarded = False

    @property
    def committed(self) -> bool:
        return self._committed

    @property
    def discarded(self) -> bool:
        return self._discarded

    @property
    def partial_text(self) -> str:
        """UX preview only — do not append this to messages."""
        return "".join(self._content_parts)

    def ingest_chunk(self, chunk: dict[str, Any]) -> str:
        """
        Ingest one SSE JSON object. Returns any new text delta (may be "").

        Learn: tool_call argument strings also arrive as deltas — buffer by index.
        """
        if self._discarded:
            raise StreamInterrupted("assembler already discarded")
        if self._committed:
            raise RuntimeError("assembler already committed")

        if chunk.get("model"):
            self._model = str(chunk["model"])
        usage = chunk.get("usage")
        if isinstance(usage, dict) and usage:
            # Some providers only send usage on the last chunk.
            self._usage = usage

        choices = chunk.get("choices") or []
        if not choices:
            return ""
        choice = choices[0]
        if choice.get("finish_reason"):
            self._finish_reason = str(choice["finish_reason"])

        delta = choice.get("delta") or {}
        if delta.get("role"):
            self._role = str(delta["role"])

        text_out = ""
        if "content" in delta and delta["content"] is not None:
            piece = str(delta["content"])
            self._content_parts.append(piece)
            text_out = piece

        for tc in delta.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            idx = int(tc.get("index") or 0)
            slot = self._tool_calls.setdefault(
                idx,
                {
                    "id": "",
                    "type": "function",
                    "function": {"name": "", "arguments": ""},
                },
            )
            if tc.get("id"):
                slot["id"] = str(tc["id"])
            if tc.get("type"):
                slot["type"] = str(tc["type"])
            fn = tc.get("function") or {}
            if fn.get("name"):
                slot["function"]["name"] = str(fn["name"])
            if fn.get("arguments"):
                slot["function"]["arguments"] += str(fn["arguments"])

        return text_out

    def discard(self) -> None:
        # --- Learn: interrupt / error → drop buffer; history stays clean ---
        self._content_parts.clear()
        self._tool_calls.clear()
        self._finish_reason = None
        self._discarded = True

    def commit(self) -> dict[str, Any]:
        """
        Finalize after stream completes cleanly.

        Learn: this is the ONLY object safe to messages.append(...).
        """
        if self._discarded:
            raise StreamInterrupted("cannot commit a discarded stream")
        if self._committed:
            raise RuntimeError("already committed")

        # --- Learn: no finish_reason / incomplete tool args → refuse commit ---
        if self._finish_reason is None and not self._content_parts and not self._tool_calls:
            raise StreamInterrupted("stream ended with empty assembler (no finish)")

        content = "".join(self._content_parts) or None
        tool_calls = None
        if self._tool_calls:
            tool_calls = [self._tool_calls[i] for i in sorted(self._tool_calls)]
            for call in tool_calls:
                if not call.get("id") or not (call.get("function") or {}).get("name"):
                    raise StreamInterrupted(
                        "partial tool_call in stream — discard, do not commit"
                    )

        assistant_message: dict[str, Any] = {"role": self._role}
        if content is not None:
            assistant_message["content"] = content
        if tool_calls is not None:
            assistant_message["tool_calls"] = tool_calls
            if "content" not in assistant_message:
                assistant_message["content"] = None

        self._committed = True
        return {
            "content": content,
            "tool_calls": tool_calls,
            "assistant_message": assistant_message,
            "finish_reason": self._finish_reason,
            "model": self._model,
            "usage": {
                "prompt_tokens": self._usage.get("prompt_tokens"),
                "completion_tokens": self._usage.get("completion_tokens"),
                "total_tokens": self._usage.get("total_tokens"),
            },
        }
