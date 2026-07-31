"""Hyper-Graph Neural Network (HGNN) memory engine.

Nodes are quranic (surah, ayah) anchors plus user-pattern memory cells.
Hyperedges bind whole *sets* of nodes — multiple ayahs, cross-referenced
historical contexts, and ongoing behavioral patterns — into unified
multidimensional clusters.  When a node fires, activation spreads across
every hyperedge it belongs to, so a single daily mistake instantly lights
up a web of verses across disparate surahs.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field


def qnode(surah: int, ayah: int) -> str:
    """Verse node id: ``q:<surah>:<ayah>``."""
    return f"q:{surah}:{ayah}"


def mnode(event_text: str) -> str:
    """Memory node id derived from the event text."""
    digest = hashlib.sha1(event_text.encode("utf-8")).hexdigest()[:12]
    return f"m:{digest}"


@dataclass
class HyperEdge:
    nodes: frozenset
    weight: float = 1.0
    created: float = 0.0
    meta: dict = field(default_factory=dict)


class HyperGraph:
    """A hypergraph memory layer with activation propagation."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}  # id -> {"label", "kind"}
        self.edges: list[HyperEdge] = []

    # -- construction ------------------------------------------------------
    def add_node(self, nid: str, label: str = "", kind: str = "memory") -> str:
        if nid not in self.nodes:
            self.nodes[nid] = {"label": label, "kind": kind}
        return nid

    def add_edge(self, nid_list: list[str], weight: float = 1.0, meta: dict | None = None) -> HyperEdge:
        ids = [self.add_node(n) for n in nid_list]
        edge = HyperEdge(frozenset(ids), weight, time.time(), meta or {})
        self.edges.append(edge)
        return edge

    def ingest(self, event_text: str, linked_ayahs: list[str], weight: float = 1.0,
               meta: dict | None = None) -> str:
        """Bind a behavioral event to a web of ayahs in one hyperedge.

        ``linked_ayahs`` uses ``q:<surah>:<ayah>`` node ids.
        """
        mem = mnode(event_text)
        self.add_node(mem, label=event_text[:80], kind="memory")
        targets = [self.add_node(t, label=t, kind="verse") for t in linked_ayahs]
        self.add_edge([mem] + targets, weight, meta or {"event": event_text[:200]})
        return mem

    # -- activation propagation --------------------------------------------
    def neighbors(self, nid: str) -> set[str]:
        out: set[str] = set()
        for edge in self.edges:
            if nid in edge.nodes:
                out.update(edge.nodes - {nid})
        return out

    def propagate(self, seed_ids: list[str], steps: int = 2, decay: float = 0.5) -> dict[str, float]:
        """Spread activation from seeds across shared hyperedges.

        Returns ``{node_id: activation}``; activation decays by ``decay``
        per hop and is scaled by each edge's weight.
        """
        activation: dict[str, float] = {s: 1.0 for s in seed_ids}
        frontier = list(seed_ids)
        for _ in range(steps):
            next_frontier: list[str] = []
            for nid in frontier:
                cur = activation.get(nid, 0.0)
                for edge in self.edges:
                    if nid in edge.nodes:
                        contrib = cur * edge.weight * decay
                        for other in edge.nodes - {nid}:
                            if contrib > activation.get(other, 0.0):
                                activation[other] = contrib
                                next_frontier.append(other)
            frontier = next_frontier
        return activation

    def lit_verses(self, seed_ids: list[str], threshold: float = 0.15) -> dict[str, float]:
        """The web of verses that a seed lights up, as ``"s:ayah" -> activation``."""
        act = self.propagate(seed_ids)
        verses: dict[str, float] = {}
        for nid, a in act.items():
            if nid.startswith("q:") and a >= threshold:
                verses[nid[2:]] = max(verses.get(nid[2:], 0.0), a)
        return verses

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "nodes": self.nodes,
            "edges": [
                {"nodes": sorted(e.nodes), "weight": e.weight, "created": e.created, "meta": e.meta}
                for e in self.edges
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HyperGraph":
        g = cls()
        g.nodes = data.get("nodes", {})
        g.edges = [
            HyperEdge(
                frozenset(e["nodes"]), e.get("weight", 1.0), e.get("created", 0.0), e.get("meta", {})
            )
            for e in data.get("edges", [])
        ]
        return g
