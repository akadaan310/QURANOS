"""Hierarchical Infinite Automata (HIA) kernel.

The 114 Surahs are modeled as 114 core root super-states.  Each root
materializes nested, infinitely scaling sub-states keyed by user context:
as life data streams in, the machine grows new depth inside whichever
Surah root the data activates.  Child-state keys are content-derived
(sha-1 of context), so the same context deterministically re-opens the
same sub-state — the space scales with the data, never overflows.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


def _context_key(context: str, depth: int) -> str:
    digest = hashlib.sha1(f"{depth}:{context}".encode("utf-8")).hexdigest()
    return digest[:10]


@dataclass
class HIState:
    """One node of the hierarchical automaton."""

    id: str
    label: str
    depth: int
    parent: "HIState | None" = None
    children: dict = field(default_factory=dict)
    activation: float = 0.0

    def materialize_child(self, key: str, label: str) -> "HIState":
        if key not in self.children:
            self.children[key] = HIState(
                id=key, label=label, depth=self.depth + 1, parent=self
            )
        return self.children[key]


class HIA:
    """A forest of 114 infinite trees rooted at the Surah super-states."""

    def __init__(self, root_labels: dict) -> None:
        # root_labels: {surah_id: (name_en, essence)}
        self.roots: dict[str, HIState] = {}
        for sid, (name, _essence) in root_labels.items():
            self.roots[str(sid)] = HIState(id=str(sid), label=name, depth=0)
        self.active: dict[str, float] = {}

    # -- accessors ---------------------------------------------------------
    def root(self, surah_id: int | str) -> HIState | None:
        return self.roots.get(str(surah_id))

    # -- dynamics ----------------------------------------------------------
    def feed(self, surah_ids, context: str, depth: int = 2) -> list[HIState]:
        """Activate roots and materialize nested sub-states from context.

        ``depth`` is the level of nesting opened per feed; deeper levels can
        always be opened later via :meth:`expand`, which is what makes the
        automaton *infinite* rather than merely deep.
        """
        materialized: list[HIState] = []
        for sid in surah_ids:
            root = self.root(sid)
            if root is None:
                continue
            root.activation = min(1.0, root.activation + 0.5)
            self.active[root.id] = round(root.activation, 3)
            node = root
            for d in range(1, depth + 1):
                key = _context_key(context, d)
                node = node.materialize_child(key, f"{root.label}:ctx{d}")
                node.activation = min(1.0, node.activation + 0.4)
                self.active[node.id] = round(node.activation, 3)
                materialized.append(node)
        return materialized

    def expand(self, surah_id: int | str, extra_levels: int, context: str) -> int:
        """Nest ``extra_levels`` further levels under a root (infinite scaling)."""
        root = self.root(surah_id)
        if root is None:
            return 0
        node = root
        total = 0
        for d in range(1, extra_levels + 1):
            key = _context_key(context, d)
            node = node.materialize_child(key, f"{root.label}:ctx{d}")
            node.activation = min(1.0, node.activation + 0.2)
            self.active[node.id] = round(node.activation, 3)
            total += 1
        return total

    # -- inspection --------------------------------------------------------
    def stats(self) -> dict:
        roots = len(self.roots)
        nodes = 0
        max_depth = 0

        def walk(s: HIState) -> None:
            nonlocal nodes, max_depth
            nodes += 1
            if s.depth > max_depth:
                max_depth = s.depth
            for child in s.children.values():
                walk(child)

        for r in self.roots.values():
            walk(r)
        return {"roots": roots, "nodes": nodes, "max_depth": max_depth, "active": len(self.active)}

    def active_snapshot(self, top: int = 10) -> list[tuple[str, float]]:
        ranked = sorted(self.active.items(), key=lambda kv: kv[1], reverse=True)
        return ranked[:top]

    def to_dict(self) -> dict:
        return {"active": self.active}
