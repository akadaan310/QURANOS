"""Robust JSON extraction from LLM free text."""
from __future__ import annotations

import json


def extract_object(text: str | None) -> dict | None:
    """Return the first top-level JSON object embedded in ``text``.

    Strategy, in order:

      1. the whole trimmed text parses as a JSON object → return it;
      2. brace-match the outermost ``{...}`` (string-aware), trying each
         candidate ``{`` as a potential start.

    Never raises — returns ``None`` when nothing parses.
    """
    if not text:
        return None
    text = text.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        obj = None
    if isinstance(obj, dict):
        return obj

    start = 0
    while True:
        start = text.find("{", start)
        if start == -1:
            return None
        end = _brace_match(text, start)
        if end != -1:
            try:
                obj = json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict):
                return obj
        start += 1


def _brace_match(text: str, start: int) -> int:
    """Index of the ``}`` matching ``text[start]`` (assumed ``{``), or -1."""
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1
