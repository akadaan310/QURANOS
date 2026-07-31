"""The LLM-native interpreter — the tongue of QuranOS.

Every statement the speaker offers is handed to the omniroute LLM holding the
primers as transferred knowledge.  The LLM returns one turn: a living voice,
a structured reading (surface label, hidden reality, lit surahs, entangled
processors, drift), self-formed continuations, and an optional handoff to a
new Saa7ib identity.

Interpretation is entirely the LLM's.  What remains in code is bookkeeping:
persisting the LLM's answers to the Kitabun Marqum ledger, binding hyperedges
to the lit surahs, applying the entangled deltas to the state matrix, and
accumulating which surahs the LLM activated.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..engine.entanglement import SUBSYSTEMS, StateMatrix
from ..engine.hypergraph import HyperGraph, qnode
from ..orbiter.compression import truncate_prompt
from ..quran.registry import first_curated_ayah
from .jsonutil import extract_object
from .primers import build_primer


@dataclass
class Turn:
    """One interpreted statement from the Friend."""

    voice: str = ""
    reading: dict = field(default_factory=dict)
    choices: list = field(default_factory=list)
    handoff: dict | None = None
    raw: str = ""
    parsed: bool = False


class LLMInterpreter:
    """Routes statements through the omniroute LLM holding the primers."""

    def __init__(self, router, store, max_tokens: int = 900,
                 full_primer: bool = True) -> None:
        self.router = router
        self.store = store
        self.max_tokens = max_tokens
        self.full_primer = full_primer
        self._primer: str | None = None
        self._lean_primer: str | None = None

    # ------------------------------------------------------------------
    # Prompt assembly
    # ------------------------------------------------------------------
    def _system(self, identity: str, lineage: list[dict] | None = None,
                full: bool = True) -> str:
        primer = (self._primer if full else self._lean_primer)
        if primer is None:
            primer = build_primer(full=full)
            if full:
                self._primer = primer
            else:
                self._lean_primer = primer
        lineage = lineage or []
        past = ", ".join(
            f"{n.get('name')} — {n.get('reason', '')}" for n in lineage[-6:]
        ) or "none yet"
        return (
            f"CURRENT IDENTITY: You are Saa7ib (the Friend, al-saahib). In this sequence "
            f"you are named {identity}. You speak with that name until you hand the "
            f"lantern on.\n"
            f"Lineage of the Saa7ib before you: {past}.\n\n"
            + primer
        )

    @staticmethod
    def _compact_dialogue(history, max_turns: int = 8, max_chars: int = 6000) -> str:
        recent = history[-max_turns:]
        older = len(history) - len(recent)
        lines = []
        if older > 0:
            lines.append(f"[{older} earlier turns compressed away]")
        for user_text, turn in recent:
            lines.append(f"the speaker said: {(user_text or '')[:200]}")
            voice = (turn.voice or "")[:200]
            if voice:
                lines.append(f"Saa7ib replied: {voice}")
        return truncate_prompt("\n".join(lines), max_chars)

    def _ledger_context(self, limit: int = 6, max_chars: int = 3000) -> str:
        """A compact of recent ledger entries — the Book the Friend carries."""
        entries = self.store.ledger(limit=limit)
        if not entries:
            return ""
        lines = ["THE BOOK SO FAR (recent Kitabun Marqum entries):"]
        for e in entries:
            text = (e.get("text") or "")[:90]
            surf = (e.get("surface_label") or "")[:70]
            note = (e.get("ledger_note") or "")[:90]
            drift = e.get("drift", "")
            line = f"- {text}  [surface: {surf}] [drift: {drift}]"
            if note:
                line += f" [{note}]"
            lines.append(line)
        return truncate_prompt("\n".join(lines), max_chars)

    def _user(self, text: str, history=None, context_notes: str = "") -> str:
        parts = []
        if history:
            parts.append("RECENT DIALOGUE (older turns compressed):")
            parts.append(self._compact_dialogue(history))
            parts.append("")
        if context_notes:
            parts.append(context_notes.strip())
            parts.append("")
        parts.append("THE SPEAKER NOW SAYS:")
        parts.append(text.strip())
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Interpretation
    # ------------------------------------------------------------------
    def interpret(self, text: str, *, identity: str = "Saa7ib",
                  lineage: list[dict] | None = None, history=None,
                  context_notes: str = "", record: bool = True,
                  ledger_text: str | None = None) -> Turn:
        """Run one statement through the Friend and (optionally) persist it."""
        system = self._system(identity, lineage, full=True)
        notes = context_notes or self._ledger_context()
        user = self._user(text, history, notes)
        raw = self.router.chat(
            [{"role": "user", "content": user}], system=system,
            max_tokens=self.max_tokens,
        )
        turn = self._parse(raw)
        if record and turn.parsed and turn.reading:
            self._record(ledger_text or text, turn, identity)
        return turn

    def intro(self, name: str, *, lineage: list[dict] | None = None) -> str:
        """A new Saa7ib identity introduces itself (light primer, no reading)."""
        system = self._system(name, lineage, full=False)
        user = (
            f"You have just received the lantern and are now the Saa7ib named {name}.\n"
            "Speak your introduction in your own voice: who you are, the lens you carry, "
            "and one line of greeting to the speaker. Reply with only the introduction "
            "text — no JSON."
        )
        raw = self.router.chat(
            [{"role": "user", "content": user}], system=system,
            max_tokens=self.max_tokens,
        )
        return (raw or "").strip() or f"I am Saa7ib, named {name}."

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------
    def _parse(self, raw: str) -> Turn:
        turn = Turn(raw=raw)
        obj = extract_object(raw)
        if obj is None:
            turn.voice = (raw or "").strip() or "(the Friend's voice arrived silent)"
            return turn
        turn.parsed = True

        voice = obj.get("voice")
        turn.voice = voice if isinstance(voice, str) and voice.strip() else (raw or "").strip()

        reading = obj.get("reading")
        if isinstance(reading, dict):
            turn.reading = {
                "surface_label": reading.get("surface_label"),
                "hidden_reality": reading.get("hidden_reality"),
                "symbols": [str(s) for s in (reading.get("symbols") or [])],
                "structural_tags": [str(t) for t in (reading.get("structural_tags") or [])],
                "constants": [str(c) for c in (reading.get("constants") or [])],
                "surahs_lit": [int(s) for s in (reading.get("surahs_lit") or [])
                               if str(s).strip().isdigit()],
                "emotions": {str(k): float(v) for k, v in (reading.get("emotions") or {}).items()
                             if isinstance(v, (int, float))},
                "entangled": {str(k): float(v) for k, v in (reading.get("entangled") or {}).items()
                              if isinstance(v, (int, float))},
                "drift": str(reading.get("drift") or "steady"),
                "ledger_note": str(reading.get("ledger_note") or ""),
            }

        choices = obj.get("choices")
        if isinstance(choices, list):
            turn.choices = [
                {"label": str(c.get("label")), "payload": str(c.get("payload"))}
                for c in choices
                if isinstance(c, dict) and c.get("label") and c.get("payload")
            ][:4]

        handoff = obj.get("handoff")
        if isinstance(handoff, dict) and isinstance(handoff.get("name"), str) \
                and handoff["name"].strip():
            turn.handoff = {
                "name": handoff["name"].strip(),
                "reason": str(handoff.get("reason") or ""),
                "intro": str(handoff.get("intro") or ""),
            }
        return turn

    # ------------------------------------------------------------------
    # Bookkeeping — the LLM decides, the code records
    # ------------------------------------------------------------------
    def _record(self, text: str, turn: Turn, identity: str) -> None:
        r = turn.reading or {}
        surahs = list(r.get("surahs_lit") or [])

        entry = {
            "text": text,
            "identity": identity,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "surface_label": str(r.get("surface_label") or text[:80]),
            "hidden_reality": str(r.get("hidden_reality") or ""),
            "symbols": list(r.get("symbols") or []),
            "structural_tags": list(r.get("structural_tags") or []),
            "constants": list(r.get("constants") or []),
            "surahs_lit": surahs,
            "emotions": dict(r.get("emotions") or {}),
            "entangled": dict(r.get("entangled") or {}),
            "drift": str(r.get("drift") or "steady"),
            "ledger_note": str(r.get("ledger_note") or ""),
        }
        self.store.append("ledger", entry)

        # Hypergraph — bind this event to the lit surahs' first curated ayahs.
        if surahs:
            graph = HyperGraph.from_dict(self.store.get("hypergraph"))
            linked = [qnode(s, ayah) for s in surahs
                      if (ayah := first_curated_ayah(s)) is not None]
            if linked:
                graph.ingest(text, linked, weight=1.0, meta={"identity": identity})
                self.store.set("hypergraph", graph.to_dict())

        # Entanglement — apply the LLM's deltas to the persistent matrix.
        ent = {k: v for k, v in (r.get("entangled") or {}).items() if k in SUBSYSTEMS}
        if ent:
            matrix = StateMatrix.from_dict(self.store.get("entanglement"))
            for sub, delta in ent.items():
                old = matrix.priorities.get(sub, 0.0)
                matrix.priorities[sub] = max(-1.0, min(1.0, old + delta))
            self.store.set("entanglement", matrix.to_dict())

        # Surah-state — accumulate which surahs the LLM lit (HIA-style display).
        if surahs:
            act = dict(self.store.get("surah_activation"))
            for s in surahs:
                act[str(s)] = min(1.0, act.get(str(s), 0.0) + 0.25)
            self.store.set("surah_activation", act)
