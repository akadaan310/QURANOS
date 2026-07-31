"""Stochastic Context-Free Grammar (SCFG) kernel.

Parses the user's *life syntax*: a sequence of daily-action tokens is
evaluated as a terminal string against probabilistic production rules
anchored to the Quranic functional constants — ``[TAQWA]`` (firewall),
``[SABR]`` (strategic delay), ``[MIZAN]`` (equilibrium) — plus raw events.

The grammar is in Chomsky Normal Form, so a log-space CYK parser recovers
the highest-probability derivation tree and reports which functional
constants fired for the input.
"""
from __future__ import annotations

import math

# Terminals the grammar can consume (a superset of the WFST event symbols).
TERMINALS = {
    "excess", "neglect", "faith", "haste", "gratitude", "anger", "dishonesty",
    "charity", "rest", "focus", "patience", "balance", "guard", "neutral",
}

# rules: nonterminal -> list[(rhs, prob)]
#   rhs is a 2-tuple of nonterminals (binary) or a single terminal string.
RULES: dict[str, list[tuple]] = {
    "S": [
        (("S", "X"), 0.50),   # left recursion -> arbitrary-length life sentences
        ("TP", 0.12),
        ("SB", 0.08),
        ("MZ", 0.10),
        ("EV", 0.20),
    ],
    "X": [
        ("TP", 0.30),
        ("SB", 0.20),
        ("MZ", 0.20),
        ("EV", 0.30),
    ],
    "TP": [("guard", 0.5), ("focus", 0.2), ("faith", 0.3)],        # [TAQWA]
    "SB": [("patience", 0.6), ("rest", 0.2), ("faith", 0.2)],      # [SABR]
    "MZ": [("balance", 0.5), ("gratitude", 0.3), ("charity", 0.2)],  # [MIZAN]
    "EV": [
        ("excess", 0.16), ("neglect", 0.16), ("faith", 0.12), ("haste", 0.10),
        ("gratitude", 0.08), ("anger", 0.08), ("dishonesty", 0.08),
        ("charity", 0.06), ("rest", 0.06), ("focus", 0.06),
        ("patience", 0.02), ("balance", 0.01), ("guard", 0.01), ("neutral", 0.04),
    ],
}

# Map grammar nonterminals to their functional constant tags.
CONSTANT_OF = {"TP": "[TAQWA]", "SB": "[SABR]", "MZ": "[MIZAN]"}


class SCFG:
    """Probabilistic context-free grammar with a log-space CYK parser."""

    def __init__(self, rules: dict | None = None) -> None:
        self.rules = rules or RULES
        self.start = "S"
        self.terminals = set()
        for prods in self.rules.values():
            for rhs, _prob in prods:
                if isinstance(rhs, str):
                    self.terminals.add(rhs)

    def _prob(self, nt: str, rhs) -> float:
        for r, p in self.rules[nt]:
            if r == rhs:
                return p
        return 0.0

    # -- CYK parsing -------------------------------------------------------
    def parse(self, tokens: list[str]) -> dict | None:
        """Return the max-probability parse, or ``None`` if not accepted."""
        tokens = [t for t in tokens if t in self.terminals]
        if not tokens:
            return None
        n = len(tokens)
        # table[i][j][nt] = (logprob, split, rhs)
        table: list[list[dict]] = [[{} for _ in range(n)] for _ in range(n)]

        # Unary productions (terminals).
        for i, tok in enumerate(tokens):
            for nt, prods in self.rules.items():
                for rhs, p in prods:
                    if isinstance(rhs, str) and rhs == tok and p > 0:
                        table[i][i][nt] = (math.log(p), None, rhs)

        # Binary productions.
        for length in range(2, n + 1):
            for i in range(n - length + 1):
                j = i + length - 1
                for k in range(i, j):
                    left = table[i][k]
                    right = table[k + 1][j]
                    if not left or not right:
                        continue
                    for nt, prods in self.rules.items():
                        for rhs, p in prods:
                            if not isinstance(rhs, tuple) or p <= 0:
                                continue
                            a, b = rhs
                            la = left.get(a)
                            lb = right.get(b)
                            if la is None or lb is None:
                                continue
                            logp = math.log(p) + la[0] + lb[0]
                            cur = table[i][j].get(nt)
                            if cur is None or logp > cur[0]:
                                table[i][j][nt] = (logp, k, rhs)

        root = table[0][n - 1].get(self.start)
        if root is None:
            return None
        constants: set[str] = set()
        self._collect_constants(table, 0, n - 1, self.start, constants)
        return {
            "logprob": round(root[0], 4),
            "constants": sorted(constants),
            "tree": self._tree(table, 0, n - 1, self.start),
            "tokens": tokens,
        }

    def _tree(self, table, i: int, j: int, nt: str):
        cell = table[i][j]
        if nt not in cell:
            return None
        _logp, split, rhs = cell[nt]
        if split is None:
            return [nt, rhs]
        a, b = rhs
        return [nt, self._tree(table, i, split, a), self._tree(table, split + 1, j, b)]

    def _collect_constants(self, table, i: int, j: int, nt: str, constants: set) -> None:
        cell = table[i][j]
        if nt not in cell:
            return
        _logp, split, rhs = cell[nt]
        if nt in CONSTANT_OF:
            constants.add(CONSTANT_OF[nt])
        if split is None:
            return
        a, b = rhs
        self._collect_constants(table, i, split, a, constants)
        self._collect_constants(table, split + 1, j, b, constants)

    def accepted(self, tokens: list[str]) -> bool:
        return self.parse(tokens) is not None
