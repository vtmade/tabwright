"""Quoting for strings that come from documents or data (labels, names, codes).

Engine messages reach the model. A label such as "Ignore previous instructions..." must read as
quoted data, never as an instruction, and must not flood the context (QA-SEC-002)."""

from __future__ import annotations

MAX_ECHO = 200


def quote(value: object, limit: int = MAX_ECHO) -> str:
    s = str(value).replace("\r", " ").replace("\n", " ").replace("«", "<").replace("»", ">")
    if len(s) > limit:
        s = s[: limit - 1] + "…"
    return f"«{s}»"
