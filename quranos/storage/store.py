"""Atomic JSON persistence for the OS.

The behavioral ledger (Kitabun Marqum), hypergraph, entanglement matrix,
active HIA states, and custom vectors all live in a single state file
written atomically (temp-file + rename) so a crash mid-write never
corrupts the OS state.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    """Thin wrapper over a JSON state file with atomic writes."""

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / "state.json"
        self._data = self._load()

    # -- internals ---------------------------------------------------------
    def _load(self) -> dict:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return {}
        return {}

    def save(self) -> None:
        fd, tmp = tempfile.mkstemp(dir=str(self.data_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.state_file)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    # -- section access ----------------------------------------------------
    def get(self, section: str, default=None):
        return self._data.get(section, default if default is not None else {})

    def set(self, section: str, value) -> None:
        self._data[section] = value
        self.save()

    def update(self, section: str, **fields) -> None:
        self._data.setdefault(section, {})
        self._data[section].update(fields)
        self.save()

    def append(self, section: str, item) -> None:
        self._data.setdefault(section, [])
        self._data[section].append(item)
        self.save()

    def ledger(self, limit: int | None = None) -> list:
        entries = self._data.get("ledger", [])
        return entries if limit is None else entries[-limit:]
