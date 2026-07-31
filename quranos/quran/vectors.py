"""Default Navigation Vectors — exactly 30 operational lenses.

Each vector is a structural primitive the OS uses to read any Surah or Ayah
as live-state.  The registry is deliberately open: when the Wali and Mufassir
agents detect a personalized crossover paradigm not cleanly captured by the
30 defaults, the self-evolving loop generates Vector #31, #32, ... — writing
the processing module into ``custom/vectors/`` and appending to the runtime
array.
"""
from __future__ import annotations

import json
import re

from ..storage.store import Store
from ..orbiter.compression import compact_ledger

# fmt: off
DEFAULT_VECTORS: list[dict] = [
    {"id": "AL-PORTAL", "name": "The Entrypoint Vector",
     "formula": "Calibrates the root intentionality and contextual baseline of the selected text.",
     "template": "Calibrate the root intentionality and the contextual baseline this text establishes for a life being processed. Return: (1) root intentionality, (2) contextual baseline, (3) the systemic entry condition it activates."},
    {"id": "AL-MIZAN", "name": "The Equilibrium Vector",
     "formula": "Extracts the exact systemic balances, polar opposites, and physical/spiritual weights measured in the verse.",
     "template": "Extract the exact systemic balances, the polar opposites, and the physical/spiritual weights this verse measures. Return: (1) opposing poles, (2) weight scales engaged, (3) what the verse's equilibrium demands."},
    {"id": "AT-TAQWA", "name": "The Firewall Vector",
     "formula": "Identifies vulnerabilities, open ports, and defensive behaviors specified to guard the user's mind against systemic hacks.",
     "template": "Identify the vulnerabilities, open ports, and defensive behaviors this verse specifies to guard the mind against systemic hacks. Return: (1) vulnerability list, (2) open ports, (3) firewall rules to deploy."},
    {"id": "AL-GHAFLAH", "name": "The Disruption Vector",
     "formula": "Measures the precise layer of mundane illusion or unconsciousness that this specific text is engineered to shatter.",
     "template": "Measure the precise layer of mundane illusion or unconsciousness this text is engineered to shatter. Return: (1) the illusion layer, (2) the shatter mechanism, (3) the wakefulness threshold it sets."},
    {"id": "AL-KAHF", "name": "The Stasis Vector",
     "formula": "Triggers temporal dilation; analyzes the hidden, slow-cooked mercy behind apparent real-world loss or delays.",
     "template": "Trigger temporal dilation. Analyze the hidden, slow-cooked mercy behind apparent real-world loss or delay. Return: (1) the apparent loss, (2) the hidden mercy schedule, (3) the patience protocol."},
    {"id": "AL-KHIDR", "name": "The Paradox Vector",
     "formula": "Reveals counter-intuitive, multi-layered systemic adjustments where a perceived misfortune actively averts a catastrophic alternative.",
     "template": "Reveal the counter-intuitive, multi-layered systemic adjustments where a perceived misfortune averts a catastrophic alternative. Return: (1) the apparent misfortune, (2) the averted catastrophe, (3) the adjustment to the mental model."},
    {"id": "AL-HADID", "name": "The Forged Vector",
     "formula": "Extracts commands for raw structural strength, high discipline, friction-resistance, and internal sacrifice.",
     "template": "Extract commands for raw structural strength, high discipline, friction-resistance, and internal sacrifice. Return: (1) strength commands, (2) discipline requirements, (3) the sacrifice ledger."},
    {"id": "AN-NUR", "name": "The Illumination Vector",
     "formula": "Maps out a step-by-step diagnostic to disperse creeping psychological darkness and chronic anxiety.",
     "template": "Map a step-by-step diagnostic to disperse creeping psychological darkness and chronic anxiety. Return: (1) darkness vectors, (2) light sources, (3) the sequential illumination steps."},
    {"id": "AL-FURQAN", "name": "The Binary Split Vector",
     "formula": "Executes a clean-cut logical separation between absolute reality and deceptive, grey-area compromises.",
     "template": "Execute a clean-cut logical separation between absolute reality and deceptive grey-area compromises. Return: (1) the real, (2) the deceptive compromise, (3) the line of separation."},
    {"id": "KITABUN_MARQUM", "name": "The Immutable Ledger Vector",
     "formula": "Triggers the historical and behavioral registry tracking how this verse logs user choices over time.",
     "template": "Trigger the historical and behavioral registry. Track how this verse logs user choices over time. Return: (1) ledger category, (2) the choice-metric it records, (3) what recent life-log entries look like through this verse."},
    {"id": "YA-SIN", "name": "The Reactor Vector",
     "formula": "Injects intense spiritual energy and rapid-frequency operational vitality into the current active user state.",
     "template": "Inject intense spiritual energy and rapid-frequency operational vitality into the current active user state. Return: (1) energy signature, (2) frequency ramp, (3) vitality commands."},
    {"id": "AL-MUZAMMIL", "name": "The Isolation Vector",
     "formula": "Initiates low-noise, deep-night processing frameworks to synthesize high-energy resilience for future runtime loops.",
     "template": "Initiate low-noise, deep-night processing frameworks to synthesize high-energy resilience for future runtime loops. Return: (1) noise quarantine, (2) night processing protocol, (3) resilience synthesis output."},
    {"id": "AL-MUDATHTHIR", "name": "The Mobilization Vector",
     "formula": "Issues a system-wide command to strip off comforting delusions, stand up, and execute tasks.",
     "template": "Issue a system-wide command to strip off comforting delusions, stand up, and execute tasks. Return: (1) delusions to strip, (2) the stand-up command, (3) execution list."},
    {"id": "AL-ASR", "name": "The Clock Vector",
     "formula": "Evaluates the real-time expiration rate of the user's temporal currency against structural net losses.",
     "template": "Evaluate the real-time expiration rate of the user's temporal currency against structural net losses. Return: (1) temporal currency, (2) expiration rate, (3) net loss ledger."},
    {"id": "AT-TIN", "name": "The Optimization Vector",
     "formula": "Charts the user's current behavioral performance curve between the absolute apex of potential and systemic rot.",
     "template": "Chart the user's current behavioral performance curve between the absolute apex of potential and systemic rot. Return: (1) apex configuration, (2) current curve point, (3) optimization delta."},
    {"id": "AL-QADR", "name": "The Compression Vector",
     "formula": "Emulates hyper-dense processing windows, mapping how vast systemic outputs can condense into a singular block of time.",
     "template": "Emulate hyper-dense processing windows: map how vast systemic outputs condense into a singular block of time. Return: (1) dense window, (2) compression ratio, (3) what single block holds the whole output."},
    {"id": "AR-RAHMAN", "name": "The Symmetry Vector",
     "formula": "Generates a complete mathematical map of the dual balances, cosmic pairings, and systemic grace across the user's horizon.",
     "template": "Generate a complete mathematical map of the dual balances, cosmic pairings, and systemic grace across the user's horizon. Return: (1) dual balances, (2) cosmic pairings, (3) the grace gradient."},
    {"id": "AT-TAWBAH", "name": "The Realignment Vector",
     "formula": "Executes an aggressive purging cycle, forcing the immediate dropping of systemic dependencies and toxic data ties.",
     "template": "Execute an aggressive purging cycle: force the immediate dropping of systemic dependencies and toxic data ties. Return: (1) dependencies to drop, (2) purge sequence, (3) the clean-state output."},
    {"id": "AL-MUTAFFIFIN", "name": "The Fraud Detector Vector",
     "formula": "Scans the user's current micro-interactions for casual asymmetric ethics (demanding fairness while giving short change).",
     "template": "Scan the user's current micro-interactions for casual asymmetric ethics — demanding fairness while giving short change. Return: (1) fairness demanded, (2) short change given, (3) the recalibration rule."},
    {"id": "AL-ANKABUT", "name": "The Web Analyzer Vector",
     "formula": "Profiles the user's external network dependencies and fragile coping systems that collapse under environmental pressure.",
     "template": "Profile the user's external network dependencies and fragile coping systems that collapse under environmental pressure. Return: (1) dependency list, (2) fragility score, (3) the collapse-point warning."},
    {"id": "AL-HUMAZAH", "name": "The Cynicism Filter Vector",
     "formula": "Blocks ambient social noise, malicious metrics, and the illusion that hoarded materials guarantee system stability.",
     "template": "Block ambient social noise, malicious metrics, and the illusion that hoarded materials guarantee system stability. Return: (1) noise sources, (2) false metrics, (3) the filter rule."},
    {"id": "AL-IKHLAS", "name": "The Core Singularity Vector",
     "formula": "Hard-locks the entire processing pipeline to a single, undivided, uncompromised source code / root server authority.",
     "template": "Hard-lock the entire processing pipeline to a single, undivided, uncompromised source-code / root-server authority. Return: (1) the single root, (2) locked-out noise, (3) the singularity invariant."},
    {"id": "AL-FALAQ", "name": "The Dawn Break Vector",
     "formula": "Deploys proactive shielding parameters against hidden environmental malice and ambient toxicity.",
     "template": "Deploy proactive shielding parameters against hidden environmental malice and ambient toxicity. Return: (1) hidden malice sources, (2) shield parameters, (3) the dawn-break command."},
    {"id": "AN-NAS", "name": "The Internal Firewall Vector",
     "formula": "Screens and actively neutralizes loops of whisperings, self-sabotaging thoughts, and invasive social scripts.",
     "template": "Screen and neutralize loops of whisperings, self-sabotaging thoughts, and invasive social scripts. Return: (1) whisper loops, (2) neutralizing protocol, (3) the internal firewall rule."},
    {"id": "AL-FIL", "name": "The Asymmetric Collapse Vector",
     "formula": "Models how massive, heavily optimized material threats in the user's life can dissolve via microscopic vectors.",
     "template": "Model how massive, heavily optimized material threats dissolve via microscopic vectors. Return: (1) the massive threat, (2) the microscopic vector, (3) the collapse projection."},
    {"id": "MA_KANA_MUHAMMAD", "name": "The Anti-Lineage Vector",
     "formula": "Disconnects the user from inherited biases, historical patterns, and tribal frameworks to enforce direct accountability.",
     "template": "Disconnect the user from inherited biases, historical patterns, and tribal frameworks to enforce direct accountability. Return: (1) inherited bias, (2) the disconnect, (3) direct-accountability protocol."},
    {"id": "QAUL_AZ_ZUR", "name": "The Synthetic Data Vector",
     "formula": "Runs real-time validation to catch and flag personal or cultural rationalizations acting as authentic data.",
     "template": "Run real-time validation to catch and flag personal or cultural rationalizations acting as authentic data. Return: (1) rationalization, (2) validation test, (3) the authentic-data flag."},
    {"id": "INNA_AL_BATILA", "name": "The Vacuum Vector",
     "formula": "Calculates the exact structural lifespan and inevitable self-destruction of an ongoing illusion.",
     "template": "Calculate the exact structural lifespan and inevitable self-destruction of an ongoing illusion. Return: (1) the illusion, (2) lifespan calculation, (3) the self-destruction projection."},
    {"id": "YAMSHOONA_HAWNAA", "name": "The Pace Vector",
     "formula": "Artificially dampens interface rendering speed to force high-fidelity sensory and analytical awareness of an event.",
     "template": "Artificially dampen interface rendering speed to force high-fidelity sensory and analytical awareness. Return: (1) the slowed event, (2) the fidelity gain, (3) the awareness protocol."},
    {"id": "AL-MUJRIMUN_SIMAHUM", "name": "The Metadata Exposure Vector",
     "formula": "Correlates the user's internal spiritual compromises directly to visible physical patterns and stress behaviors.",
     "template": "Correlate the user's internal spiritual compromises directly to visible physical patterns and stress behaviors. Return: (1) internal compromise, (2) external signature, (3) the exposure map."},
]
# fmt: on

assert len(DEFAULT_VECTORS) == 30, "The registry must contain exactly 30 default vectors"


def default_vector(vector_id: str) -> dict | None:
    for v in DEFAULT_VECTORS:
        if v["id"] == vector_id:
            return v
    return None


class VectorRegistry:
    """Default vectors plus any Forge-generated custom vectors."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.custom: list[dict] = store.get("custom_vectors", [])

    def list_all(self) -> list[dict]:
        return DEFAULT_VECTORS + self.custom

    def get(self, vector_id: str) -> dict | None:
        v = default_vector(vector_id)
        if v:
            return v
        for c in self.custom:
            if c["id"] == vector_id:
                return c
        return None

    def add_custom(self, vector: dict) -> dict:
        vector = dict(vector)
        vector.setdefault("index", 31 + len(self.custom))
        self.custom.append(vector)
        self.store.set("custom_vectors", self.custom)
        return vector

    def count(self) -> int:
        return len(self.list_all())


# --------------------------------------------------------------------------
# Self-evolving exploration loop.
# --------------------------------------------------------------------------
def _extract_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def evaluate_new_vector(registry: VectorRegistry, router, store: Store,
                        forge=None, wali_system: str | None = None) -> dict | None:
    """Wali + Mufassir review the ledger; propose Vector #31+ if warranted.

    When a genuinely new crossover paradigm emerges, the proposed vector is
    appended to the runtime array and its processing module is written into
    the operating directory by the Forge.
    """
    if not router.has_endpoint():
        return None  # agentic evaluation requires a live endpoint
    ledger = store.ledger(limit=20)
    system = wali_system or (
        "You are Wali, the guardian supervisor of the QuranOS kernel. "
        "You review life-logs and decide whether a NEW navigation vector "
        "(beyond the 30 defaults) is warranted."
    )
    user = (
        "Recent life-logs (Kitabun Marqum):\n"
        + compact_ledger(ledger)
        + "\n\n"
        + "The 30 existing vectors are: "
        + ", ".join(v["id"] for v in DEFAULT_VECTORS)
        + "\n\n"
        + "If a unique, personalized crossover paradigm has emerged that is NOT cleanly "
        "captured by any of the 30 defaults, propose exactly one new vector. "
        'Otherwise reply {"new_vector": null}.\n'
        'Reply ONLY with JSON: {"new_vector": {"id": "...", "name": "...", "formula": "...", "template": "..."} | null}'
    )
    try:
        text = router.chat([{"role": "user", "content": user}], system=system, max_tokens=600)
    except Exception:
        return None
    payload = _extract_json(text)
    if not payload:
        return None
    new_vector = payload.get("new_vector")
    if not new_vector or not new_vector.get("id"):
        return None
    vector = registry.add_custom(new_vector)
    # The Forge writes the processing module into the operating directory.
    try:
        if forge is not None:
            forge.generate_vector_module(vector, vector.get("index", 31))
    except Exception:
        pass
    return vector
