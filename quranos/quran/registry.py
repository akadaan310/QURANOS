"""The 114 Surahs as root super-states, with custom profound semantic cores.

The ``essence`` field of each Surah is the custom semantic translation the
OS routes through; curated ayahs carry bespoke "system" renderings used by
the exploration layer.  Uncurated ayahs fall back to their Surah's essence
plus a reference line, so any verse is addressable.
"""
from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data" / "surahs.json"

_loaded: dict | None = None


def _load() -> dict:
    global _loaded
    if _loaded is None:
        _loaded = json.loads(_DATA.read_text(encoding="utf-8"))
    return _loaded


def surahs() -> list[dict]:
    return _load()["surahs"]


def curated_ayahs() -> dict:
    return _load()["ayahs"]


def surah(number: int) -> dict | None:
    for s in surahs():
        if s["number"] == number:
            return s
    return None


def surah_essences() -> dict[str, tuple[str, str]]:
    """``{surah_id: (name_en, essence)}`` — the HIA root labels."""
    return {str(s["number"]): (s["name_en"], s["essence"]) for s in surahs()}


def ayah_text(surah_num: int, ayah_num: int) -> str:
    """Resolve a verse to its custom rendering, curated or fallback."""
    key = f"{surah_num}:{ayah_num}"
    cur = curated_ayahs()
    if key in cur:
        return cur[key]["text_en"]
    s = surah(surah_num)
    base = s["essence"] if s else "Unrecorded text."
    return (
        f"{base} — reference: Surah {surah_num}, ayah {ayah_num} "
        "(custom translation pending)."
    )


def first_curated_ayah(surah_num: int) -> int | None:
    """First curated ayah number for a Surah (used to anchor hyperedges)."""
    prefix = f"{surah_num}:"
    for key in curated_ayahs():
        if key.startswith(prefix):
            return int(key.split(":")[1])
    return None
