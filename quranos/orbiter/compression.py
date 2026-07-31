"""Prompt truncation & memory compression for surviving TPM/RPM limits."""
from __future__ import annotations


def estimate_tokens(text: str) -> int:
    """Cheap token estimate (~4 chars per token)."""
    return max(1, len(text) // 4)


def truncate_prompt(text: str, max_chars: int) -> str:
    """Keep head + tail when over budget, marking what was dropped."""
    if len(text) <= max_chars:
        return text
    head = max_chars // 2
    tail = max_chars // 2
    dropped = len(text) - head - tail
    return (
        text[:head]
        + f"\n[...compressed: {dropped} chars dropped...]\n"
        + text[-tail:]
    )


def compact_ledger(entries: list[dict], max_lines: int = 20, max_chars: int = 3000) -> str:
    """Reduce Kitabun Marqum entries to compact, prompt-safe lines."""
    lines = []
    for e in entries[-max_lines:]:
        text = (e.get("text") or "")[:120]
        tags = ",".join(e.get("tags") or [])
        consts = ",".join((e.get("scfg") or {}).get("constants") or [])
        line = f"- {text}"
        if tags:
            line += f"  [tags: {tags}]"
        if consts:
            line += f"  [consts: {consts}]"
        lines.append(line)
    blob = "\n".join(lines)
    return truncate_prompt(blob, max_chars)
