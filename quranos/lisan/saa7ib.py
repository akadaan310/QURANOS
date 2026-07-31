"""Saa7ib — the Friend.  The identity driver of the endless conversation.

The Friend is one companionship carried by successive named identities.  Each
identity holds the lantern under its own name, reads the speaker's statements
through the omniroute LLM, and — at the right moment — hands the lantern to a
new Saa7ib identity, recording the lineage in state.
"""
from __future__ import annotations

from ..storage.store import Store
from .interpreter import LLMInterpreter, Turn

DEFAULT_IDENTITY = "Saa7ib"

# How many (speaker, turn) exchanges the driver keeps in memory; older turns
# are compressed at prompt time rather than carried verbatim.
HISTORY_LIMIT = 12


class Saa7ib:
    """Holds the current identity, the lineage, and the running dialogue."""

    def __init__(self, interpreter: LLMInterpreter, store: Store) -> None:
        self.interp = interpreter
        self.store = store
        self.lineage: list[dict] = list(store.get("identity_lineage") or [])
        self.name: str = DEFAULT_IDENTITY
        self.history: list[tuple[str, Turn]] = []

    # -- lineage ------------------------------------------------------------
    def _record_identity(self, name: str, reason: str) -> None:
        self.lineage.append({"name": name, "reason": reason})
        self.store.set("identity_lineage", self.lineage)

    # -- lifecycle ----------------------------------------------------------
    def wake(self) -> Turn:
        """First breath: the initial identity names itself and greets."""
        raw = self.interp.intro(self.name, lineage=self.lineage)
        return Turn(voice=raw, raw=raw)

    def turn(self, text: str, context_notes: str = "") -> Turn:
        """One conversation cycle.  Returns the interpreted turn."""
        turn = self.interp.interpret(
            text,
            identity=self.name,
            lineage=self.lineage,
            history=self.history,
            context_notes=context_notes,
        )
        self.history.append((text, turn))
        self.history = self.history[-HISTORY_LIMIT:]
        return turn

    def adopt(self, handoff: dict) -> str:
        """Hand the lantern: record the handoff, adopt the new name, and return
        the new identity's introduction."""
        name = str(handoff.get("name") or DEFAULT_IDENTITY).strip() or DEFAULT_IDENTITY
        reason = str(handoff.get("reason") or "the register shifted")
        self._record_identity(name, reason)
        self.name = name
        self.history = []  # a new identity takes a fresh breath
        intro = str(handoff.get("intro") or "").strip()
        if not intro:
            intro = self.interp.intro(name, lineage=self.lineage)
        return intro

    def force_handoff(self) -> str:
        """The speaker asks for the lantern to pass (the /handoff command).

        The current identity names a successor; we adopt it and return the
        successor's introduction.
        """
        raw = self.interp.interpret(
            "The speaker asks for the lantern to pass. Name your successor — a NEW "
            "Saa7ib identity, Arabic-rooted name, distinct from every name in the "
            "lineage. Reply ONLY with the handoff JSON: "
            '{"handoff": {"name": "...", "reason": "...", "intro": "..."}}. No reading, '
            "no voice needed.",
            identity=self.name,
            lineage=self.lineage,
            history=[],
            record=False,
        )
        handoff = raw.handoff or {
            "name": None,
            "reason": "the speaker asked for a new Friend",
            "intro": "",
        }
        return self.adopt(handoff)
