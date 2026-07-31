"""Exploration subsystem — the Quran as an interactive, live-state database.

The user queries any Surah/Ayah and views it through one of the navigation
vectors.  The Mufassir processor renders the text through the vector's
lens, grounded in the verse data and the user's recent Kitabun Marqum logs.
After every deep dive the self-evolving loop runs: Wali reviews the logs
and may trigger generation of Vector #31, #32, ...
"""
from __future__ import annotations

from ..storage.store import Store
from ..orbiter.compression import compact_ledger
from . import registry
from .vectors import VectorRegistry, evaluate_new_vector


class ExploreEngine:
    def __init__(self, store: Store, router, forge=None, vectors: VectorRegistry | None = None) -> None:
        self.store = store
        self.router = router
        self.forge = forge
        self.vectors = vectors or VectorRegistry(store)

    def explore(self, surah_num: int, ayah_num: int, vector_id: str, max_tokens: int = 900) -> dict:
        """Render one verse through one navigation vector."""
        vec = self.vectors.get(vector_id)
        if vec is None:
            raise ValueError(f"Unknown vector: {vector_id}")

        text = registry.ayah_text(surah_num, ayah_num)
        surah = registry.surah(surah_num)
        header = (
            f"Surah {surah_num}: {surah['name_en']} ({surah['name_ar']}) — ayah {ayah_num}"
            if surah
            else f"Surah {surah_num}, ayah {ayah_num}"
        )
        essence = surah["essence"] if surah else ""

        template = vec["template"]
        ledger = compact_ledger(self.store.ledger(limit=12))
        system = (
            "You are Mufassir, the exegesis processor of the QuranOS kernel, "
            "working under Wali's supervision. You read a Surah/Ayah as a live "
            "computational state and render it through a specific navigation vector."
        )
        user = (
            f"Selected text:\n{header}\n{essence}\n{text}\n\n"
            f"Navigation vector: {vec['id']} — {vec['name']}. {vec['formula']}\n\n"
            f"Recent life-logs (Kitabun Marqum):\n{ledger}\n\n"
            f"Vector processing task:\n{template}\n\n"
            "Be precise, structural, and grounded in the text."
        )
        raw = self.router.chat([{"role": "user", "content": user}], system=system, max_tokens=max_tokens)

        result = {
            "vector": vec,
            "header": header,
            "text": text,
            "analysis": raw,
            "new_vector": None,
        }
        # Self-evolving exploration loop.
        try:
            result["new_vector"] = evaluate_new_vector(self.vectors, self.router, self.store, self.forge)
        except Exception:
            result["new_vector"] = None
        return result

    def explore_all(self, surah_num: int, ayah_num: int, max_tokens: int = 500) -> list[dict]:
        """Render a verse through every registered vector."""
        return [
            self.explore(surah_num, ayah_num, vec["id"], max_tokens=max_tokens)
            for vec in self.vectors.list_all()
        ]
