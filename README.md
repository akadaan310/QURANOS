# QuranOS — Quran Matrix Operating System

A hyper-agentic **Life Simulator** CLI (per `QURANOS-SPEC.txt`) that bridges
the absolute truths of the Quran into the mundane micro-events of daily life.
It peels back the surface layer of reality (`Ya'lamuna zahiran min al-hayati
ad-dunya`) and routes every habit, slip, and emotional spike through a stack
of formal-language, hypergraph, and entanglement machinery — surfacing the
multi-dimensional mechanics underneath.

Pure Python 3 stdlib. No third-party dependencies.

---

## Quick start

```bash
python -m quranos --help           # command reference
python -m quranos vectors          # the 30 default navigation vectors
python -m quranos log "I ate heavily at 11 PM" --emotion guilt:0.6
python -m quranos state            # HIA / entanglement / hypergraph / router state
python -m quranos entangle grief --magnitude 0.9
python -m quranos scan AL-MUTAFFIFIN
python -m quranos kitab            # the behavioral ledger (Kitabun Marqum)
```

Agentic subsystems (deep exploration, routing, the Forge) require a **live
LLM endpoint** — they refuse cleanly when none is configured. The default
endpoint is the omniroute proxy at `ANTHROPIC_BASE_URL` (already set in
`.claude/settings.json` for this workspace). Enable more free providers with:

```bash
export OMNIROUTE_PROXY_URL="http://localhost:20130"   # auto from ANTHROPIC_BASE_URL
export OMNIROUTE_GEMINI_KEYS="key1,key2"              # Google AI Studio (Gemini Flash)
export OMNIROUTE_GROQ_KEYS="key1"                     # Groq (Llama 3.3)
export OMNIROUTE_HF_TOKEN="hf_..."                    # Hugging Face Inference API
```

## Commands

| Command | What it does |
|---|---|
| `log "<event>" [--tags a,b] [--emotion grief:0.6]` | Ingest a real-world habit through WFST → HIA → SCFG; write the ledger |
| `explore <surah>:<ayah> [--vector AL-MIZAN] [--all]` | Navigate the Quran as a live-state DB through a navigation vector (agentic) |
| `vectors [--json]` | List the 30 default vectors (+ any Forge-generated #31+) |
| `state` | Dump HIA active states, entangled priority matrix, hypergraph stats, router status |
| `entangle <emotion> [--magnitude]` | Spike an emotional vector; entangled subsystems reprioritize instantly |
| `scan <VECTOR> [--window N] [--agentic]` | Run a scan vector (e.g. AL-MUTAFFIFIN) over recent logs |
| `kitab [--limit N]` | Print Kitabun Marqum |
| `route "<prompt>"` | Orchestrated LLM call through the Omniroute router |
| `forge "<scenario>"` | Self-building loop: classify → generate → sandbox-test → hot-swap |

## Architecture

```
quranos/
  kernel/    WFST (weighted finite-state transducers)
             HIA  (114 Surah root super-states, infinitely nested sub-states)
             SCFG (stochastic context-free grammar + CYK parser;
                   anchored to [TAQWA] [SABR] [MIZAN])
  engine/    HyperGraph (hyper-edge memory: one mistake lights a web of verses)
             entanglement (reactive global priority matrix)
             interpreter (the Life Interpreter pipeline)
  quran/     registry (114 surahs + curated ayah renderings)
             vectors (30 default navigation vectors + autonomous generation)
             explore (exploration/navigation subsystem)
  orbiter/   providers (proxy / Gemini / Groq / HuggingFace adapters)
             router (load-balance, throttle, failover, backoff)
             compression (prompt truncation & memory compression)
  forge/     sandbox (isolated subprocess exec harness)
             forge (generate → test → hot-swap self-building loop)
  storage/   atomic JSON persistence (Kitabun Marqum ledger + OS state)
  data/      surahs.json (114 semantic cores + curated ayahs)
  custom/    runtime dir the Forge hot-swaps into
```

### The Life Interpreter pipeline

```
text --tokenize--> symbols
  |--WFST-->        structural tags + trajectory weight
  |--SCFG-->        fired constants ([TAQWA]/[SABR]/[MIZAN]) + derivation tree
  |--HIA-->         materialized sub-states under activated Surah roots
  |--HyperGraph-->  hyperedge binds the event to a web of verses
  |--StateMatrix--> strong emotions entangle subsystem priorities
  `--Store-->       Kitabun Marqum ledger entry
```

### Self-evolution

- **Forge** (`forge`): when a real-world scenario has no processor, an agent
  classifies it, generates a stdlib-only Python module, sandbox-tests it
  (subprocess + timeout + `register()`/`process()` contract), and hot-swaps it
  into `custom/` with a manifest entry.
- **Vector generation**: after every deep `explore`, the Wali agent reviews
  your recent ledger; if a personalized paradigm isn't covered by the 30
  defaults, it emits Vector #31, #32, ... — written to `custom/vectors/` and
  appended to the runtime registry.

## State

Everything persists under `.quranos/state.json` (atomic writes). Delete it to
reset the OS to a clean boot.

## Tests

```bash
python -m unittest discover -s tests -v
```
