"""The Life Interpreter — the main processing pipeline.

Every real-world input is threaded through the whole OS:

    text  --tokenize-->  symbols
        |--WFST-->        structural tags + trajectory weight
        |--SCFG-->        fired constants ([TAQWA]/[SABR]/[MIZAN]) + derivation
        |--HIA-->         materialized sub-states under activated Surah roots
        |--HyperGraph-->  one mistake lights a web of verses
        |--StateMatrix--> emotional spikes entangle subsystem priorities
        `--Store-->       Kitabun Marqum ledger entry
"""
from __future__ import annotations

from ..kernel.scfg import SCFG
from ..kernel.wfst import WFST, build_default_wfst, tokenize
from ..kernel.hia import HIA
from .hypergraph import HyperGraph, qnode
from .entanglement import StateMatrix

# An emotion at or above this magnitude triggers entanglement.
EMOTION_THRESHOLD = 0.5

# Fired SCFG constants anchor the event to specific Surah roots.
CONSTANT_SURAHS: dict[str, list[int]] = {
    "[TAQWA]": [49],   # Al-Hujurat — guarding behaviors
    "[SABR]":  [103],  # Al-Asr     — patience across time
    "[MIZAN]": [55],   # Ar-Rahman  — the balance
}

# Event tokens anchor to Surah roots via the semantic index.
SYMBOL_SURAHS: dict[str, list[int]] = {
    "excess":     [7],   # Al-A'raf 7:31
    "neglect":    [76],  # Al-Insan
    "faith":      [23],  # Al-Mu'minun
    "haste":      [21],  # Al-Anbiya 21:37
    "gratitude":  [14],  # Ibrahim 14:7
    "anger":      [3],   # Aal-Imran 3:134
    "dishonesty": [83],  # Al-Mutaffifin
    "charity":    [2],   # Al-Baqarah 2:261
    "rest":       [73],  # Al-Muzzammil
    "focus":      [96],  # Al-Alaq
    "patience":   [2],   # Al-Baqarah 2:153
    "balance":    [55],  # Ar-Rahman 55:9
    "guard":      [49],  # Al-Hujurat 49:12
}

# Emotions above threshold anchor to consolation/guard surahs.
EMOTION_SURAHS: dict[str, list[int]] = {
    "grief":     [93],  # Ad-Duha
    "pride":     [104], # Al-Humazah
    "anxiety":   [24],  # An-Nur
    "anger":     [103], # Al-Asr
    "envy":      [113], # Al-Falaq
    "gratitude": [55],  # Ar-Rahman
    "fear":      [18],  # Al-Kahf
    "guilt":     [39],  # Az-Zumar 39:53
}


class LifeInterpreter:
    """Wires the kernels together for one ingestion cycle."""

    def __init__(self, store, wfst: WFST | None = None, scfg: SCFG | None = None,
                 hia: HIA | None = None, graph: HyperGraph | None = None,
                 matrix: StateMatrix | None = None) -> None:
        from ..quran.registry import surah_essences

        self.store = store
        self.wfst = wfst or build_default_wfst()
        self.scfg = scfg or SCFG()
        self.hia = hia or HIA(surah_essences())
        self.graph = graph or HyperGraph()
        self.matrix = matrix or StateMatrix()
        self._load_state()

    def _load_state(self) -> None:
        g = self.store.get("hypergraph")
        if g:
            self.graph = HyperGraph.from_dict(g)
        m = self.store.get("entanglement")
        if m:
            self.matrix = StateMatrix.from_dict(m)

    def process(self, text: str, tags: list[str] | None = None,
                emotions: dict[str, float] | None = None) -> dict:
        """Run one full life event through the OS and persist the ledger."""
        tags = tags or []
        emotions = emotions or {}
        tokens = tokenize(text)

        # -- WFST -----------------------------------------------------------
        path = self.wfst.best_path(tokens)
        wfst_outputs = path["outputs"] if path else []
        wfst_weight = round(path["weight"], 3) if path else 0.0

        # -- SCFG -----------------------------------------------------------
        parse = self.scfg.parse(tokens)
        constants = parse["constants"] if parse else []

        # -- Surah activation ----------------------------------------------
        surahs: set[int] = set()
        for c in constants:
            surahs.update(CONSTANT_SURAHS.get(c, []))
        for tok in tokens:
            surahs.update(SYMBOL_SURAHS.get(tok, []))
        for emo, mag in emotions.items():
            if mag >= EMOTION_THRESHOLD:
                surahs.update(EMOTION_SURAHS.get(emo.lower(), []))

        # -- HIA ------------------------------------------------------------
        materialized = self.hia.feed(sorted(surahs), text) if surahs else []

        # -- Hypergraph -----------------------------------------------------
        from ..quran.registry import first_curated_ayah

        linked = []
        for s in sorted(surahs):
            a = first_curated_ayah(s)
            if a:
                linked.append(qnode(s, a))
        if linked:
            self.graph.ingest(text, linked, weight=1.0, meta={"tags": tags})

        # -- Entanglement ---------------------------------------------------
        ripple: dict[str, float] = {}
        for emo, mag in emotions.items():
            if mag >= EMOTION_THRESHOLD:
                ripple.update(self.matrix.spike(emo.lower(), mag))

        # -- Ledger ---------------------------------------------------------
        entry = {
            "text": text,
            "tags": tags,
            "tokens": tokens,
            "wfst": {
                "outputs": wfst_outputs,
                "weight": wfst_weight,
                "states": path["states"] if path else [],
            },
            "scfg": {
                "constants": constants,
                "logprob": round(parse["logprob"], 4) if parse else None,
            },
            "surahs": sorted(surahs),
            "emotions": emotions,
            "ripple": ripple,
        }
        self.store.append("ledger", entry)
        self.store.set("hypergraph", self.graph.to_dict())
        self.store.set("entanglement", self.matrix.to_dict())
        self._persist_hia()
        return entry

    def _persist_hia(self) -> None:
        self.store.set("hia_active", dict(self.hia.active_snapshot(top=50)))
