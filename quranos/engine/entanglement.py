"""Quantum-Entangled State-Spaces (algorithmic emulation).

A reactive global state matrix of subsystem priority vectors.  The pairs
below are the entanglement graph: when the user's logged emotional state
vector spikes (e.g. a sudden spike of grief or pride), the operational
priority vectors of the entangled subsystems shift *immediately* — in
O(number of pairs), with no sequential database search — so the OS
re-allocates attention to the relevant processing routines instantly.
"""
from __future__ import annotations

import time


# The processing subsystems whose priority vectors live in the matrix.
SUBSYSTEMS: dict[str, str] = {
    "ad_duha_processor":    "Ad-Duha consolation reactor",
    "humazah_processor":    "Al-Humazah cynicism filter",
    "tawbah_processor":     "At-Tawbah purging cycle",
    "nur_processor":        "An-Nur illumination diagnostic",
    "ghafilah_processor":   "Al-Ghaflah disruption vector",
    "kahf_processor":       "Al-Kahf stasis/mercy engine",
    "mizan_processor":      "Al-Mizan equilibrium tracker",
    "taqwa_processor":      "At-Taqwa firewall",
    "sabr_processor":       "As-Sabr latency engine",
    "asr_processor":        "Al-Asr clock",
}

# emotion -> [(subsystem, coupling factor), ...]
# Negative factors de-prioritize (drop out of the active set).
ENTANGLEMENT_PAIRS: dict[str, list[tuple[str, float]]] = {
    "grief":     [("ad_duha_processor", 0.6), ("tawbah_processor", 0.2), ("kahf_processor", 0.2)],
    "pride":     [("humazah_processor", 0.6), ("mizan_processor", -0.3)],
    "anxiety":   [("nur_processor", 0.6), ("asr_processor", 0.2)],
    "anger":     [("sabr_processor", 0.5), ("taqwa_processor", 0.3)],
    "envy":      [("humazah_processor", 0.3), ("ghafilah_processor", 0.4)],
    "gratitude": [("mizan_processor", 0.5), ("nur_processor", 0.2)],
    "fear":      [("kahf_processor", 0.4), ("sabr_processor", 0.3)],
    "guilt":     [("tawbah_processor", 0.6), ("ad_duha_processor", 0.2)],
}


class StateMatrix:
    """Global priority matrix for all subsystems."""

    def __init__(self) -> None:
        self.priorities: dict[str, float] = {name: 0.0 for name in SUBSYSTEMS}
        self.history: list[dict] = []

    def spike(self, emotion: str, magnitude: float = 1.0) -> dict[str, float]:
        """Entangle an emotional spike into the subsystem priorities.

        Returns the delta ripple ``{subsystem: change}``.  O(#pairs).
        """
        emotion = emotion.lower()
        pairs = ENTANGLEMENT_PAIRS.get(emotion, [])
        ripple: dict[str, float] = {}
        for sub, factor in pairs:
            old = self.priorities.get(sub, 0.0)
            new = max(-1.0, min(1.0, old + magnitude * factor))
            self.priorities[sub] = new
            ripple[sub] = round(new - old, 3)
        self.history.append(
            {"emotion": emotion, "magnitude": magnitude, "ripple": ripple, "when": time.time()}
        )
        return ripple

    def decay(self, rate: float = 0.1) -> None:
        """Relax priorities back toward baseline between sessions."""
        for key in self.priorities:
            v = self.priorities[key]
            self.priorities[key] = v - v * rate

    def top(self, k: int = 3) -> list[tuple[str, float]]:
        return sorted(self.priorities.items(), key=lambda kv: kv[1], reverse=True)[:k]

    def matrix(self) -> dict[str, float]:
        return dict(self.priorities)

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        return {"priorities": self.priorities, "history": self.history[-50:]}

    @classmethod
    def from_dict(cls, data: dict) -> "StateMatrix":
        m = cls()
        if data:
            m.priorities = {**m.priorities, **(data.get("priorities") or {})}
            m.history = data.get("history") or []
        return m
