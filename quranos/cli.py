"""QuranOS CLI dispatcher.

Every command runs the OS once: local math engines always work; agentic
subsystems (explore / route / forge) require a live endpoint and refuse
cleanly when none is configured.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .config import Config


# --------------------------------------------------------------------------
# Presentation helpers
# --------------------------------------------------------------------------
class _C:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    CYAN = "\033[36m"
    RESET = "\033[0m"


def _paint(code: str, text: str) -> str:
    return f"{code}{text}{_C.RESET}" if sys.stdout.isatty() else text


def _utf8() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


# --------------------------------------------------------------------------
# Shared wiring
# --------------------------------------------------------------------------
def build_router(cfg: Config):
    from .orbiter.providers import GeminiFlash, GroqLlama, HFInference, OmnirouteProxy
    from .orbiter.router import Router

    providers = []
    proxy = OmnirouteProxy(cfg.proxy_url, cfg.proxy_token)
    if proxy.is_enabled():
        providers.append(proxy)
    gemini = GeminiFlash(cfg.gemini_keys)
    if gemini.is_enabled():
        providers.append(gemini)
    groq = GroqLlama(cfg.groq_keys)
    if groq.is_enabled():
        providers.append(groq)
    hf = HFInference(cfg.hf_token)
    if hf.is_enabled():
        providers.append(hf)
    return Router(providers, max_prompt_chars=cfg.max_prompt_chars, request_timeout=cfg.request_timeout)


def parse_emotions(spec: str | None) -> dict[str, float]:
    out: dict[str, float] = {}
    if not spec:
        return out
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            name, mag = part.rsplit(":", 1)
            try:
                out[name.strip().lower()] = float(mag)
            except ValueError:
                out[name.strip().lower()] = 1.0
        else:
            out[part.lower()] = 1.0
    return out


def parse_ref(ref: str) -> tuple[int, int]:
    if ":" in ref:
        surah_s, ayah_s = ref.split(":", 1)
        return int(surah_s), int(ayah_s)
    return int(ref), 1


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
def cmd_vectors(args, cfg: Config) -> int:
    from .quran.vectors import DEFAULT_VECTORS, VectorRegistry
    from .storage.store import Store

    store = Store(cfg.data_dir)
    registry = VectorRegistry(store)
    vectors = registry.list_all()
    if args.json:
        print(json.dumps(vectors, ensure_ascii=False, indent=2))
        return 0
    print(_paint(_C.BOLD, f"QuranOS Navigation Vectors — {registry.count()} registered"))
    for v in vectors:
        custom = "" if v in DEFAULT_VECTORS else _paint(_C.CYAN, " (custom)")
        print(f"  {v['id']:<26} {v['name']}{custom}")
    print()
    print(_paint(_C.DIM, "Use: quranos explore <surah>:<ayah> --vector <ID>"))
    return 0


def cmd_log(args, cfg: Config) -> int:
    """Ingest one statement through the Friend (the omniroute LLM)."""
    from .lisan.interpreter import LLMInterpreter
    from .storage.store import Store

    store = Store(cfg.data_dir)
    router = build_router(cfg)
    interp = LLMInterpreter(router, store, max_tokens=900)
    lineage = store.get("identity_lineage") or []
    identity = lineage[-1]["name"] if lineage else "Saa7ib"

    notes = ""
    emotions = parse_emotions(args.emotion)
    if emotions:
        notes = ("The speaker explicitly flagged these emotions: "
                 + ", ".join(f"{k}:{v}" for k, v in emotions.items()))

    turn = interp.interpret(args.event, identity=identity, record=True, context_notes=notes)
    if not turn.parsed or not turn.reading:
        print(_paint(_C.RED, "the Friend's reading could not be parsed; nothing recorded."))
        print(turn.voice)
        return 2
    r = turn.reading
    print(_paint(_C.BOLD, "KITABUN MARQUM — ledger entry written"))
    print(f"  identity    : {identity}")
    print(f"  surface     : {r.get('surface_label', '')}")
    print(f"  hidden      : {r.get('hidden_reality', '')}")
    if r.get("symbols"):
        print(f"  symbols     : {', '.join(r['symbols'])}")
    if r.get("structural_tags"):
        print(f"  tags        : {' '.join(r['structural_tags'])}")
    if r.get("constants"):
        print(f"  constants   : {' '.join(r['constants'])}")
    if r.get("surahs_lit"):
        print(f"  surahs lit  : {', '.join(str(s) for s in r['surahs_lit'])}")
    if r.get("entangled"):
        print("  entangled   : " + ", ".join(f"{k}{v:+.2f}" for k, v in r["entangled"].items()))
    if r.get("drift"):
        print(f"  drift       : {r['drift']}")
    if r.get("ledger_note"):
        print(f"  ledger      : {r['ledger_note']}")
    print()
    print(_paint(_C.DIM, "the Friend:"))
    print(turn.voice)
    return 0


def cmd_state(args, cfg: Config) -> int:
    """Dump OS state — reconstructed from the LLM's stored bookkeeping."""
    from .engine.entanglement import SUBSYSTEMS, StateMatrix
    from .quran.registry import surah
    from .storage.store import Store

    store = Store(cfg.data_dir)
    lineage = store.get("identity_lineage") or []
    act = store.get("surah_activation") or {}

    print(_paint(_C.BOLD, "SAA7IB — THE FRIEND"))
    name = lineage[-1]["name"] if lineage else "Saa7ib"
    print(f"  current     : {name}")
    if lineage:
        print(f"  lineage     : " + " → ".join(n["name"] for n in lineage))
    else:
        print(f"  lineage     : (the first Saa7ib has not yet named itself)")

    print(_paint(_C.BOLD, "HIERARCHICAL INFINITE AUTOMATA"))
    print(f"  surah roots : 114")
    print(f"  activated   : {len(act)}")
    top = sorted(act.items(), key=lambda kv: kv[1], reverse=True)[:5]
    if top:
        shown = []
        for sid, val in top:
            info = surah(int(sid))
            shown.append(f"{sid}({info['name_en'] if info else ''})@{val}")
        print(f"  top active  : " + ", ".join(shown))

    print(_paint(_C.BOLD, "ENTANGLED STATE MATRIX"))
    matrix = StateMatrix.from_dict(store.get("entanglement"))
    for sub, prio in matrix.top(k=6):
        label = SUBSYSTEMS.get(sub, sub)
        print(f"  {sub:<22} {prio:+.2f}   {label}")

    print(_paint(_C.BOLD, "HYPERGRAPH MEMORY"))
    g = store.get("hypergraph") or {}
    print(f"  nodes       : {len(g.get('nodes', {}))}")
    print(f"  hyperedges  : {len(g.get('edges', []))}")
    print(f"  ledger size : {len(store.ledger())}")

    router = build_router(cfg)
    rstat = router.status()
    print(_paint(_C.BOLD, "OMNIROUTE ORCHESTRATOR"))
    print(f"  enabled     : {', '.join(rstat['enabled']) or '(none)'}")
    print(f"  cooling     : {', '.join(rstat['cooling']) or '(none)'}")
    print(f"  stats       : requests={rstat['stats']['requests']} failures={rstat['stats']['failures']} "
          f"last={rstat['stats']['last_provider']}")
    return 0


def cmd_entangle(args, cfg: Config) -> int:
    from .engine.interpreter import LifeInterpreter
    from .engine.entanglement import SUBSYSTEMS
    from .storage.store import Store

    store = Store(cfg.data_dir)
    interpreter = LifeInterpreter(store)
    ripple = interpreter.matrix.spike(args.emotion, args.magnitude)
    interpreter.store.set("entanglement", interpreter.matrix.to_dict())

    print(_paint(_C.BOLD, f"ENTANGLEMENT — {args.emotion} spike (magnitude {args.magnitude})"))
    if not ripple:
        print(_paint(_C.YELLOW, "  no subsystem is entangled with this emotion; matrix unchanged"))
    for sub, delta in sorted(ripple.items(), key=lambda kv: -kv[1]):
        print(f"  {sub:<22} {delta:+.2f}   {SUBSYSTEMS.get(sub, '')}")
    print(_paint(_C.BOLD, "  now prioritizing:"))
    for sub, prio in interpreter.matrix.top(k=3):
        print(f"    {sub:<22} {prio:+.2f}")
    return 0


def cmd_kitab(args, cfg: Config) -> int:
    from .quran.registry import surah
    from .storage.store import Store

    store = Store(cfg.data_dir)
    entries = store.ledger(limit=args.limit)
    if not entries:
        print(_paint(_C.DIM, "Ledger is empty. Speak with the Friend first: python -m quranos"))
        return 0
    print(_paint(_C.BOLD, f"KITABUN MARQUM — {len(entries)} entries"))
    arrows = {"drift": "▼", "steady": "→", "ascend": "▲"}
    for i, e in enumerate(entries, 1):
        arrow = arrows.get(e.get("drift", ""), "·")
        identity = e.get("identity", "Saa7ib")
        text = e.get("text", "")[:90]
        print(f"  {i:>3}. {arrow} [{identity}] {text}")
        if e.get("surface_label"):
            print(f"       surface : {e['surface_label'][:90]}")
        if e.get("hidden_reality"):
            print(f"       hidden  : {e['hidden_reality'][:120]}")
        if e.get("ledger_note"):
            print(f"       note    : {e['ledger_note'][:110]}")
        surahs = e.get("surahs_lit", [])
        if surahs:
            names = []
            for s in surahs[:6]:
                info = surah(int(s))
                names.append(f"{s}" + (f"({info['name_en']})" if info else ""))
            print(f"       surahs  : {', '.join(names)}")
    return 0


def cmd_explore(args, cfg: Config) -> int:
    from .forge.forge import Forge
    from .quran.explore import ExploreEngine
    from .storage.store import Store

    store = Store(cfg.data_dir)
    router = build_router(cfg)
    forge = Forge(store, router, timeout=cfg.forge_timeout)
    engine = ExploreEngine(store, router, forge=forge)
    surah_num, ayah_num = parse_ref(args.ref)

    if args.all:
        from .quran.vectors import VectorRegistry
        registry = VectorRegistry(store)
        for v in registry.list_all():
            print(_paint(_C.BOLD, f"== {v['id']} — {v['name']} =="))
            try:
                result = engine.explore(surah_num, ayah_num, v["id"], max_tokens=args.max_tokens)
                print(result["analysis"])
            except Exception as e:  # noqa: BLE001 - surfaced per-vector
                print(_paint(_C.RED, f"  failed: {e}"))
            print()
        return 0

    result = engine.explore(surah_num, ayah_num, args.vector.upper(), max_tokens=args.max_tokens)
    vec = result["vector"]
    print(_paint(_C.BOLD, f"== {result['header']} =="))
    print(_paint(_C.CYAN, f"   vector: {vec['id']} — {vec['name']}"))
    print()
    print(result["analysis"])
    if result.get("new_vector"):
        nv = result["new_vector"]
        print()
        print(_paint(_C.GREEN, f"  [FORGE] new vector generated: {nv['id']} (#{nv.get('index', '31+')})"))
    return 0


def cmd_scan(args, cfg: Config) -> int:
    """Aggregate the LLM-derived ledger fields through a vector lens."""
    from .quran.registry import surah
    from .quran.vectors import VectorRegistry
    from .storage.store import Store

    store = Store(cfg.data_dir)
    registry = VectorRegistry(store)
    vec = registry.get(args.vector.upper())
    if vec is None:
        print(_paint(_C.RED, f"unknown vector: {args.vector}"))
        return 2

    entries = store.ledger(limit=args.window)
    print(_paint(_C.BOLD, f"STRUCTURAL SCAN — {vec['id']} over last {len(entries)} ledger entries"))
    print(_paint(_C.DIM, vec["formula"]))
    if not entries:
        print(_paint(_C.DIM, "  ledger is empty."))
        return 0

    tags: dict[str, int] = {}
    constants: dict[str, int] = {}
    symbols: dict[str, int] = {}
    surah_counts: dict[str, int] = {}
    ent: dict[str, float] = {}
    drift = 0
    for e in entries:
        for t in e.get("structural_tags", []):
            tags[t] = tags.get(t, 0) + 1
        for c in e.get("constants", []):
            constants[c] = constants.get(c, 0) + 1
        for s in e.get("symbols", []):
            symbols[s] = symbols.get(s, 0) + 1
        for s in e.get("surahs_lit", []):
            k = str(s)
            surah_counts[k] = surah_counts.get(k, 0) + 1
        for sub, delta in (e.get("entangled") or {}).items():
            try:
                ent[sub] = ent.get(sub, 0.0) + float(delta)
            except (TypeError, ValueError):
                pass
        if e.get("drift") == "drift":
            drift += 1

    if tags:
        print(_paint(_C.BOLD, "  structural tags:"))
        for t, count in sorted(tags.items(), key=lambda kv: -kv[1]):
            print(f"    {t:<28} x{count}")
    if symbols:
        print(_paint(_C.BOLD, "  symbols:"))
        for s, count in sorted(symbols.items(), key=lambda kv: -kv[1])[:8]:
            print(f"    {s:<28} x{count}")
    if constants:
        print(_paint(_C.BOLD, "  functional constants:"))
        for c, count in sorted(constants.items(), key=lambda kv: -kv[1]):
            print(f"    {c:<28} x{count}")
    if surah_counts:
        print(_paint(_C.BOLD, "  surahs firing:"))
        for s, count in sorted(surah_counts.items(), key=lambda kv: -kv[1])[:8]:
            info = surah(int(s))
            print(f"    {s} {info['name_en'] if info else '':<24} x{count}")
    if ent:
        print(_paint(_C.BOLD, "  entangled subsystem deltas:"))
        for sub, delta in sorted(ent.items(), key=lambda kv: -kv[1]):
            print(f"    {sub:<28} {delta:+.2f}")
    risk = drift / len(entries)
    print(_paint(_C.BOLD, "  drift exposure"))
    print(f"    drift-marked events : {drift}/{len(entries)}")
    print(f"    drift ratio         : {risk:.0%}")

    if args.agentic:
        router = build_router(cfg)
        if not router.has_endpoint():
            print(_paint(_C.YELLOW, "  --agentic requested but no live endpoint is configured; skipped"))
            return 0
        from .orbiter.compression import compact_ledger
        system = "You are Wali, the guardian supervisor of QuranOS. Run the requested scan vector over the ledger."
        user = (
            f"Scan vector: {vec['id']} — {vec['name']}. {vec['formula']}\n"
            f"Ledger:\n{compact_ledger(entries)}\n\n"
            "Produce the vector's structural output for this user's recent life-logs."
        )
        print(_paint(_C.BOLD, "  agentic reading:"))
        print(router.chat([{"role": "user", "content": user}], system=system, max_tokens=args.max_tokens))
    return 0


def cmd_route(args, cfg: Config) -> int:
    router = build_router(cfg)
    system = args.system
    print(_paint(_C.CYAN, f"[router] enabled={router.status()['enabled'] or '(none)'}"))
    text = router.chat([{"role": "user", "content": args.prompt}], system=system, max_tokens=args.max_tokens)
    print(text)
    print(_paint(_C.DIM, f"[router] served by {router.stats['last_provider']} "
                         f"(requests={router.stats['requests']})"))
    return 0


def cmd_forge(args, cfg: Config) -> int:
    from .forge.forge import Forge
    from .storage.store import Store

    store = Store(cfg.data_dir)
    router = build_router(cfg)
    forge = Forge(store, router, timeout=cfg.forge_timeout)
    result = forge.run(args.scenario, max_tokens=args.max_tokens)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_talk(args, cfg: Config) -> int:
    """The endless Saa7ib conversation — the unified QuranOS experience."""
    from .lisan.session import run_session
    return run_session(cfg)


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="quranos",
        description="Quran Matrix Operating System — the endless Saa7ib conversation.",
        epilog="The default experience is the conversation: just run `quranos` (or `talk`). "
               "Local tools (vectors/kitab/state/scan/entangle) work without an endpoint; the "
               "conversation, log, explore, route, and forge need a live endpoint via "
               "OMNIROUTE_PROXY_URL / ANTHROPIC_BASE_URL.",
    )
    p.add_argument("--version", action="version", version=f"quranos {__version__}")
    sub = p.add_subparsers(dest="command", metavar="<command>")

    sp = sub.add_parser("talk", help="the endless Saa7ib conversation (the default)")
    sp.set_defaults(func=cmd_talk)

    sp = sub.add_parser("log", help="ingest a real-world life event into the OS")
    sp.add_argument("event")
    sp.add_argument("--tags", default=None, help="comma-separated tags")
    sp.add_argument("--emotion", default=None, help="emotion:magnitude pairs, e.g. grief:0.6,guilt:0.4")
    sp.set_defaults(func=cmd_log)

    sp = sub.add_parser("explore", help="navigate the Quran through a navigation vector (agentic)")
    sp.add_argument("ref", help="<surah>:<ayah>, e.g. 103:1")
    sp.add_argument("--vector", default="AL-MIZAN", help="navigation vector id")
    sp.add_argument("--all", action="store_true", help="run every registered vector")
    sp.add_argument("--max-tokens", type=int, default=900)
    sp.set_defaults(func=cmd_explore)

    sp = sub.add_parser("vectors", help="list the navigation vectors")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_vectors)

    sp = sub.add_parser("state", help="dump OS state (HIA, entanglement, hypergraph, router)")
    sp.set_defaults(func=cmd_state)

    sp = sub.add_parser("entangle", help="spike an emotional vector into the state matrix")
    sp.add_argument("emotion")
    sp.add_argument("--magnitude", type=float, default=1.0)
    sp.set_defaults(func=cmd_entangle)

    sp = sub.add_parser("scan", help="run a scan vector over recent ledger entries")
    sp.add_argument("vector", help="vector id, e.g. AL-MUTAFFIFIN")
    sp.add_argument("--window", type=int, default=10)
    sp.add_argument("--agentic", action="store_true", help="add a Wali deep read (needs endpoint)")
    sp.add_argument("--max-tokens", type=int, default=600)
    sp.set_defaults(func=cmd_scan)

    sp = sub.add_parser("kitab", help="print the behavioral ledger (Kitabun Marqum)")
    sp.add_argument("--limit", type=int, default=20)
    sp.set_defaults(func=cmd_kitab)

    sp = sub.add_parser("route", help="orchestrated LLM call through the Omniroute router")
    sp.add_argument("prompt")
    sp.add_argument("--system", default=None)
    sp.add_argument("--max-tokens", type=int, default=512)
    sp.set_defaults(func=cmd_route)

    sp = sub.add_parser("forge", help="self-building loop: generate a processor for a new scenario")
    sp.add_argument("scenario")
    sp.add_argument("--max-tokens", type=int, default=900)
    sp.set_defaults(func=cmd_forge)

    return p


def main(argv: list[str] | None = None) -> int:
    _utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = Config.from_env()
    if not getattr(args, "func", None):
        from .lisan.session import run_session
        return run_session(cfg)
    try:
        return args.func(args, cfg) or 0
    except KeyboardInterrupt:
        print()
        return 130
    except Exception as e:  # noqa: BLE001 - top-level guard
        from .orbiter.providers import ProviderError
        from .orbiter.router import NoEndpointConfiguredError

        if isinstance(e, NoEndpointConfiguredError):
            print(_paint(_C.RED, f"ENDPOINT BLOCKED: {e}"))
            print(_paint(_C.DIM, "Hint: run `python -m quranos state` to inspect the router; "
                                 "set OMNIROUTE_PROXY_URL / ANTHROPIC_BASE_URL to enable the proxy."))
        elif isinstance(e, ProviderError):
            print(_paint(_C.RED, f"ROUTER FAILURE: {e}"))
        else:
            print(_paint(_C.RED, f"ERROR: {e}"))
            if getattr(args, "verbose", False):
                raise
        return 2
