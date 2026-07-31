"""The Saa7ib conversational session — the unified QuranOS experience.

``python -m quranos`` boots into this endless conversation.  One Friend, many
named identities: each turn the omniroute LLM speaks in the current identity's
voice, renders a structured reading of what was said, offers self-formed
continuations, and — when the register shifts — hands the lantern to a new
named Saa7ib.
"""
from __future__ import annotations

import os

# Terminal colors (kept local so the session never depends on the CLI module).
_BOLD = "\033[1m"
_DIM = "\033[2m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_RED = "\033[31m"
_CYAN = "\033[36m"
_RESET = "\033[0m"


def _paint(code: str, text: str) -> str:
    import sys
    return f"{code}{text}{_RESET}" if sys.stdout.isatty() else text


def _A(**kw):
    """A tiny attribute namespace so session slash commands can reuse cli.cmd_*."""
    from types import SimpleNamespace
    return SimpleNamespace(**kw)


_HELP = """\
commands inside the conversation:
  /state              the OS state (activated surahs, entanglement, hypergraph)
  /kitab [n]          the ledger (Kitabun Marqum)
  /vectors            the 30 navigation vectors
  /scan <VECTOR>      scan recent ledger entries through a vector lens
  /explore <s>:<a>    navigate a verse through a vector (default AL-MIZAN)
        [--vector ID]
  /surah <n>          show a surah's essence and curated ayahs
  /handoff            ask the Friend to pass the lantern to a new named Saa7ib
  /help               this text
  /exit               end the session

otherwise: speak freely, or pick a numbered continuation the Friend offers.
"""


def _prompt(saa7ib) -> str:
    return f"  {_paint(_DIM, f'[{saa7ib.name}]')} you> "


def _render_turn(saa7ib, turn) -> None:
    print()
    print(_paint(_CYAN, f"[{saa7ib.name}]"))
    print(turn.voice or "(silence)")
    r = turn.reading or {}
    if r:
        print()
        print(_paint(_DIM, "— reading —"))
        if r.get("surface_label"):
            print(f"  surface   : {r['surface_label']}")
        if r.get("hidden_reality"):
            print(f"  hidden    : {r['hidden_reality']}")
        if r.get("symbols"):
            print(f"  symbols   : {', '.join(r['symbols'])}")
        if r.get("structural_tags"):
            print(f"  tags      : {' '.join(r['structural_tags'])}")
        if r.get("constants"):
            print(f"  constants : {' '.join(r['constants'])}")
        surahs = r.get("surahs_lit") or []
        if surahs:
            from ..quran.registry import surah
            names = []
            for s in surahs:
                info = surah(int(s))
                names.append(f"{s}" + (f"({info['name_en']})" if info else ""))
            print(f"  surahs lit: {', '.join(names)}")
        if r.get("entangled"):
            print("  entangled : " + ", ".join(
                f"{k}{v:+.2f}" for k, v in r["entangled"].items()))
        drift = r.get("drift")
        if drift:
            arrow = {"drift": "▼", "steady": "→", "ascend": "▲"}.get(drift, "·")
            print(f"  drift     : {arrow} {drift}")
        if r.get("ledger_note"):
            print(f"  ledger    : {r['ledger_note']}")
    if turn.choices:
        print()
        for i, c in enumerate(turn.choices, 1):
            print(f"    {i}. {c.get('label')}")
        print(_paint(_DIM, "    (0. speak freely — any words you wish)"))


def _handle_slash(cmd: str, cfg, store, saa7ib) -> bool:
    """Handle a /command.  Returns False when the session should exit."""
    parts = cmd.split()
    name = parts[0].lower()
    rest = parts[1:]

    if name in ("/exit", "/quit"):
        return False
    if name == "/help":
        print(_HELP)
        return True
    if name == "/state":
        from ..cli import cmd_state
        cmd_state(_A(), cfg)
        return True
    if name == "/kitab":
        from ..cli import cmd_kitab
        limit = int(rest[0]) if rest and rest[0].isdigit() else 20
        cmd_kitab(_A(limit=limit), cfg)
        return True
    if name == "/vectors":
        from ..cli import cmd_vectors
        cmd_vectors(_A(json=False), cfg)
        return True
    if name == "/scan":
        from ..cli import cmd_scan
        if not rest:
            print(_paint(_RED, "/scan needs a vector id, e.g. /scan AL-ASR"))
            return True
        cmd_scan(_A(vector=rest[0].upper(), window=10, agentic=False,
                    max_tokens=600), cfg)
        return True
    if name == "/explore":
        from ..cli import cmd_explore
        ref = rest[0] if rest else None
        vec = "AL-MIZAN"
        if "--vector" in rest:
            i = rest.index("--vector")
            if i + 1 < len(rest):
                vec = rest[i + 1].upper()
        if not ref:
            print(_paint(_RED, "/explore needs a reference, e.g. /explore 93:1"))
            return True
        cmd_explore(_A(ref=ref, vector=vec, all=False, max_tokens=900), cfg)
        return True
    if name == "/surah":
        if not rest or not rest[0].isdigit():
            print(_paint(_RED, "/surah needs a number, e.g. /surah 55"))
            return True
        from ..quran import registry
        s = registry.surah(int(rest[0]))
        if not s:
            print(_paint(_RED, f"no surah {rest[0]}"))
            return True
        print()
        print(_paint(_BOLD, f"Surah {s['number']}: {s['name_en']} ({s['name_ar']})"))
        print(f"  {s['essence']}")
        for key, ayah in registry.curated_ayahs().items():
            if key.startswith(f"{s['number']}:"):
                print(_paint(_DIM, f"  {key} — {ayah['text_en'][:160]}"))
        return True
    if name == "/handoff":
        intro = saa7ib.force_handoff()
        print()
        print(_paint(_YELLOW, "— the lantern passes —"))
        print(_paint(_CYAN, f"[{saa7ib.name}]"))
        print(intro)
        return True

    print(_paint(_RED, f"unknown command: {name}  (try /help)"))
    return True


def run_session(cfg) -> int:
    from ..cli import build_router
    from ..storage.store import Store
    from .interpreter import LLMInterpreter
    from .saa7ib import Saa7ib

    store = Store(cfg.data_dir)
    router = build_router(cfg)
    if not router.has_endpoint():
        print(_paint(_RED, "ENDPOINT BLOCKED: the Friend needs a live LLM endpoint to speak."))
        print(_paint(_DIM, "Set OMNIROUTE_PROXY_URL / ANTHROPIC_BASE_URL and retry."))
        return 2

    max_tokens = int(os.environ.get("QURANOS_SESSION_TOKENS", "900"))
    full_primer = os.environ.get("QURANOS_PRIMER", "full") != "lean"
    interp = LLMInterpreter(router, store, max_tokens=max_tokens, full_primer=full_primer)
    saa7ib = Saa7ib(interp, store)

    print(_paint(_BOLD, "QURANOS"))
    print(_paint(_DIM, "the Friend awakens..."))
    intro = saa7ib.wake()
    print()
    print(_paint(_CYAN, f"[{saa7ib.name}]"))
    print(intro.voice)
    print()

    last_turn = None
    try:
        while True:
            try:
                line = input(_prompt(saa7ib))
            except (EOFError, KeyboardInterrupt):
                print()
                break
            line = line.strip()
            if not line:
                continue
            if line.startswith("/"):
                if not _handle_slash(line, cfg, store, saa7ib):
                    break
                continue
            if line.isdigit() and last_turn is not None and last_turn.choices:
                idx = int(line) - 1
                if 0 <= idx < len(last_turn.choices):
                    line = last_turn.choices[idx].get("payload")
                else:
                    print(_paint(_DIM, "no such choice — speak freely"))
                    continue
            turn = saa7ib.turn(line)
            last_turn = turn
            _render_turn(saa7ib, turn)
            if turn.handoff:
                intro = saa7ib.adopt(turn.handoff)
                last_turn = None
                print()
                print(_paint(_YELLOW, "— the lantern passes —"))
                print(_paint(_CYAN, f"[{saa7ib.name}]"))
                print(intro)
                print()
    finally:
        print(_paint(_DIM, "\nQuranOS — the Friend rests. Wa al-salam."))
    return 0
