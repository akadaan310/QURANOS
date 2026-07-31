"""Weighted Finite-State Transducers (WFST) kernel.

Accepts real-world user habits ("I ate heavily at 11 PM", "I skipped my
morning routine") as raw text, tokenizes them into event symbols, and maps
them through a weighted state machine of life-trajectory states.  Each
transition emits a *structural output tag* (e.g. ``[MIZAN_SHIFT]``,
``[TAQWA_GUARD]``) that the rest of the OS consumes as a computational
output.

Weight semantics: higher total weight == stronger alignment signal.
Positive transitions reinforce Taqwa-aligned paths; negative weights flag
Ghaflah/drift risk.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator, Optional


# --------------------------------------------------------------------------
# Habit lexicon: raw English phrases -> event symbols.
# Order matters; longer/more specific patterns are matched first.
# --------------------------------------------------------------------------
HABIT_LEXICON: list[tuple[str, str]] = [
    (r"ate\s+(heavily|a lot|much|too much|excessively)", "excess"),
    (r"(overeat|overate|overeating|binge|binging|overindulge)", "excess"),
    (r"late\s+night\s+(meal|eating|snack)", "excess"),
    (r"skipped\s+(my\s+|the\s+)?(routine|morning|prayer|prayers|worship|salah)", "neglect"),
    (r"(neglect|ignored|avoided|abandoned|missed)\s+", "neglect"),
    (r"(prayed|prayer|prayers|wudu|tahajjud|read quran|quran|dhikr|fasted|fasting)", "faith"),
    (r"(rushed|hurried|hastily|haste|impatient|rushing)", "haste"),
    (r"(grateful|gratitude|thankful|shukr|thanked)", "gratitude"),
    (r"(angry|anger|rage|yelled|furious|snapped)", "anger"),
    (r"(lied|dishonest|cheated|deceived|lying)", "dishonesty"),
    (r"(gave|charity|sadaqah|helped|donated|gave away)", "charity"),
    (r"(rested|slept well|rest|recovered|took rest)", "rest"),
    (r"(focused|concentrated|studied|worked deeply|deep work)", "focus"),
    (r"(patient|patience|endured|endurance|sabr)", "patience"),
    (r"(balanced|measure|moderation|temperate|proportion)", "balance"),
    (r"(guarded|vigilant|watchful|aware|mindful|guarding)", "guard"),
]


def tokenize(text: str) -> list[str]:
    """Map a free-text life event to an ordered list of event symbols.

    Overlapping matches are resolved longest-first, left to right.
    Returns ``["neutral"]`` when nothing in the lexicon fires.
    """
    low = text.lower()
    matches: list[tuple[int, int, str]] = []
    for pattern, sym in HABIT_LEXICON:
        for m in re.finditer(pattern, low):
            matches.append((m.start(), m.end(), sym))
    matches.sort(key=lambda t: (t[0], -(t[1] - t[0])))
    selected: list[str] = []
    last_end = -1
    for start, end, sym in matches:
        if start >= last_end:
            selected.append(sym)
            last_end = end
    return selected or ["neutral"]


@dataclass
class Transition:
    to: str
    weight: float
    output: str = ""


class WFST:
    """A weighted finite-state transducer.

    States are life-trajectory states; the input alphabet is event symbols;
    outputs are structural tags.  ``best_path`` runs Viterbi decoding and
    returns the maximum-weight path from the start state to an accept state.
    """

    def __init__(self) -> None:
        self.states: set[str] = set()
        self.start: Optional[str] = None
        self.accept: set[str] = set()
        self._table: dict[tuple[str, str], list[Transition]] = {}

    # -- construction ------------------------------------------------------
    def add_state(self, name: str, accept: bool = False) -> None:
        self.states.add(name)
        if accept:
            self.accept.add(name)

    def set_start(self, name: str) -> None:
        self.start = name
        self.states.add(name)

    def add(self, src: str, symbol: str, dst: str, weight: float, output: str = "") -> None:
        self.add_state(src)
        self.add_state(dst)
        self._table.setdefault((src, symbol), []).append(Transition(dst, weight, output))

    def out(self, src: str, symbol: str) -> list[Transition]:
        return self._table.get((src, symbol), [])

    def transitions(self, src: str) -> Iterator[Transition]:
        for (state, _sym), trans in self._table.items():
            if state == src:
                yield from trans

    # -- decoding ----------------------------------------------------------
    def best_path(self, symbols: list[str]) -> Optional[dict]:
        """Viterbi: max-total-weight path from start to an accept state.

        Returns ``None`` if the input cannot be consumed at all.  If no path
        lands on an accept state, falls back to the best reachable path so
        the pipeline always yields *something* to interpret.
        """
        if self.start is None or not symbols:
            return None
        # state -> (weight, [(symbol, output, from_state, to_state)])
        best: dict[str, tuple[float, list[tuple]]] = {self.start: (0.0, [])}
        for sym in symbols:
            nxt: dict[str, tuple[float, list[tuple]]] = {}
            for state, (w, path) in best.items():
                for tr in self.out(state, sym):
                    cand = w + tr.weight
                    npath = path + [(sym, tr.output, state, tr.to)]
                    if tr.to not in nxt or cand > nxt[tr.to][0]:
                        nxt[tr.to] = (cand, npath)
            best = nxt
            if not best:
                break
        accept_cands = [(w, p) for s, (w, p) in best.items() if s in self.accept]
        cands = accept_cands or list(best.values())
        if not cands:
            return None
        w, path = max(cands, key=lambda c: c[0])
        return {
            "weight": round(w, 3),
            "outputs": [o for _s, o, _f, _t in path],
            "states": [self.start] + [t for _s, _o, _f, t in path],
        }


# --------------------------------------------------------------------------
# The default Life-WFST graph.
# --------------------------------------------------------------------------
def build_default_wfst() -> WFST:
    g = WFST()
    g.set_start("GROUND")
    for st in ("GROUND", "TRAJECTORY", "DRIFT", "GUARD", "BALANCE", "RESET"):
        g.add_state(st)
    g.add_state("ASCEND", accept=True)

    def T(src, sym, dst, w, out=""):
        g.add(src, sym, dst, w, out)

    # ---- GROUND (baseline) ----
    T("GROUND", "faith", "TRAJECTORY", 3.0, "[TAQWA_ACTIVE]")
    T("GROUND", "gratitude", "BALANCE", 2.0, "[MIZAN_STEADY]")
    T("GROUND", "charity", "TRAJECTORY", 3.0, "[MIZAN_SURPLUS]")
    T("GROUND", "rest", "BALANCE", 1.0, "[STASIS_OK]")
    T("GROUND", "focus", "TRAJECTORY", 2.0, "[FOCUS_LOCK]")
    T("GROUND", "patience", "BALANCE", 2.0, "[SABR_LATENCY]")
    T("GROUND", "balance", "BALANCE", 2.0, "[MIZAN_STEADY]")
    T("GROUND", "guard", "GUARD", 2.0, "[TAQWA_GUARD]")
    T("GROUND", "excess", "DRIFT", -1.0, "[GHAFLAH_RISK]")
    T("GROUND", "neglect", "DRIFT", -1.0, "[GHAFLAH_RISK]")
    T("GROUND", "haste", "DRIFT", -1.0, "[MIZAN_SHIFT]")
    T("GROUND", "anger", "DRIFT", -1.0, "[SABR_OVERRIDE]")
    T("GROUND", "dishonesty", "DRIFT", -2.0, "[QAUL_AZ_ZUR]")
    T("GROUND", "neutral", "GROUND", 0.0, "[NOISE]")

    # ---- TRAJECTORY (aligned momentum) ----
    T("TRAJECTORY", "faith", "TRAJECTORY", 3.0, "[TAQWA_COMPOUND]")
    T("TRAJECTORY", "gratitude", "BALANCE", 2.0, "[SHUKR_LOCK]")
    T("TRAJECTORY", "charity", "TRAJECTORY", 3.0, "[KITAB_MARQUM:+1]")
    T("TRAJECTORY", "rest", "TRAJECTORY", 1.0, "[STASIS_OK]")
    T("TRAJECTORY", "focus", "TRAJECTORY", 2.0, "[FOCUS_LOCK]")
    T("TRAJECTORY", "patience", "BALANCE", 2.0, "[SABR_LATENCY]")
    T("TRAJECTORY", "balance", "BALANCE", 2.0, "[MIZAN_STEADY]")
    T("TRAJECTORY", "guard", "GUARD", 2.0, "[TAQWA_GUARD]")
    T("TRAJECTORY", "excess", "DRIFT", -2.0, "[MIZAN_BREACH]")
    T("TRAJECTORY", "neglect", "DRIFT", -2.0, "[GHAFLAH_BREACH]")
    T("TRAJECTORY", "haste", "DRIFT", -1.0, "[MIZAN_SHIFT]")
    T("TRAJECTORY", "anger", "DRIFT", -2.0, "[SABR_OVERRIDE]")
    T("TRAJECTORY", "dishonesty", "DRIFT", -3.0, "[QAUL_AZ_ZUR]")
    T("TRAJECTORY", "neutral", "TRAJECTORY", 0.0, "[NOISE]")

    # ---- DRIFT (disconnection) ----
    T("DRIFT", "faith", "RESET", 4.0, "[TAWBAH_SIGNAL]")
    T("DRIFT", "patience", "RESET", 3.0, "[SABR_RECOVER]")
    T("DRIFT", "gratitude", "RESET", 3.0, "[SHUKR_RECOVER]")
    T("DRIFT", "charity", "RESET", 3.0, "[MIZAN_SURPLUS]")
    T("DRIFT", "guard", "GUARD", 3.0, "[TAQWA_GUARD]")
    T("DRIFT", "focus", "TRAJECTORY", 2.0, "[RECOVERY]")
    T("DRIFT", "balance", "BALANCE", 2.0, "[MIZAN_RECOVER]")
    T("DRIFT", "rest", "DRIFT", 1.0, "[NOISE]")
    T("DRIFT", "excess", "DRIFT", -2.0, "[DRIFT_COMPOUND]")
    T("DRIFT", "neglect", "DRIFT", -2.0, "[DRIFT_COMPOUND]")
    T("DRIFT", "anger", "DRIFT", -1.0, "[SABR_OVERRIDE]")
    T("DRIFT", "haste", "DRIFT", -1.0, "[NOISE]")
    T("DRIFT", "dishonesty", "DRIFT", -3.0, "[QAUL_AZ_ZUR]")
    T("DRIFT", "neutral", "DRIFT", 0.0, "[NOISE]")

    # ---- GUARD (firewall raised) ----
    T("GUARD", "faith", "TRAJECTORY", 3.0, "[WALL_HOLDS]")
    T("GUARD", "charity", "TRAJECTORY", 3.0, "[MIZAN_SURPLUS]")
    T("GUARD", "patience", "BALANCE", 2.0, "[SABR_LATENCY]")
    T("GUARD", "gratitude", "BALANCE", 2.0, "[SHUKR_LOCK]")
    T("GUARD", "balance", "BALANCE", 2.0, "[MIZAN_STEADY]")
    T("GUARD", "focus", "TRAJECTORY", 2.0, "[FOCUS_LOCK]")
    T("GUARD", "guard", "GUARD", 3.0, "[WALL_UP]")
    T("GUARD", "rest", "GUARD", 1.0, "[NOISE]")
    T("GUARD", "excess", "GUARD", -1.0, "[FILTERED]")
    T("GUARD", "neglect", "GUARD", -1.0, "[FILTERED]")
    T("GUARD", "anger", "GUARD", -1.0, "[FILTERED]")
    T("GUARD", "haste", "GUARD", -1.0, "[FILTERED]")
    T("GUARD", "dishonesty", "DRIFT", -2.0, "[QAUL_AZ_ZUR]")
    T("GUARD", "neutral", "GUARD", 0.0, "[NOISE]")

    # ---- BALANCE (mizan engaged) ----
    T("BALANCE", "faith", "TRAJECTORY", 2.0, "[MIZAN_TO_TAQWA]")
    T("BALANCE", "gratitude", "BALANCE", 2.0, "[SHUKR_LOCK]")
    T("BALANCE", "charity", "BALANCE", 2.0, "[MIZAN_SURPLUS]")
    T("BALANCE", "rest", "BALANCE", 1.0, "[STASIS_OK]")
    T("BALANCE", "patience", "BALANCE", 2.0, "[SABR_LATENCY]")
    T("BALANCE", "balance", "BALANCE", 2.0, "[MIZAN_STEADY]")
    T("BALANCE", "guard", "GUARD", 2.0, "[TAQWA_GUARD]")
    T("BALANCE", "focus", "TRAJECTORY", 2.0, "[FOCUS_LOCK]")
    T("BALANCE", "excess", "DRIFT", -1.0, "[MIZAN_BREACH]")
    T("BALANCE", "neglect", "DRIFT", -1.0, "[GHAFLAH_RISK]")
    T("BALANCE", "haste", "DRIFT", -1.0, "[MIZAN_SHIFT]")
    T("BALANCE", "anger", "DRIFT", -1.0, "[SABR_OVERRIDE]")
    T("BALANCE", "dishonesty", "DRIFT", -2.0, "[QAUL_AZ_ZUR]")
    T("BALANCE", "neutral", "BALANCE", 0.0, "[NOISE]")

    # ---- RESET (tawbah realignment) ----
    T("RESET", "faith", "ASCEND", 3.0, "[REALIGNED]")
    T("RESET", "gratitude", "ASCEND", 2.0, "[CLEANSED]")
    T("RESET", "charity", "ASCEND", 3.0, "[KITAB_MARQUM:+1]")
    T("RESET", "patience", "ASCEND", 2.0, "[SABR_ACCEPT]")
    T("RESET", "rest", "RESET", 1.0, "[NOISE]")
    T("RESET", "guard", "GUARD", 2.0, "[TAQWA_GUARD]")
    T("RESET", "balance", "BALANCE", 2.0, "[MIZAN_RECOVER]")
    T("RESET", "focus", "TRAJECTORY", 2.0, "[RECOVERY]")
    T("RESET", "excess", "DRIFT", -1.0, "[RELAPSE]")
    T("RESET", "neglect", "DRIFT", -1.0, "[RELAPSE]")
    T("RESET", "haste", "DRIFT", -1.0, "[NOISE]")
    T("RESET", "anger", "DRIFT", -1.0, "[SABR_OVERRIDE]")
    T("RESET", "dishonesty", "DRIFT", -2.0, "[QAUL_AZ_ZUR]")
    T("RESET", "neutral", "RESET", 0.0, "[NOISE]")

    return g
