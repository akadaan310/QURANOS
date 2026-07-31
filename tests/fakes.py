"""Shared fake providers / routers for the test suite.

These let the orchestrator, exploration, and Forge logic be exercised
deterministically without any live network.
"""
from quranos.orbiter.providers import (
    InvalidResponseError,
    ProviderUnavailableError,
    RateLimitedError,
)
from quranos.orbiter.router import NoEndpointConfiguredError

OK = "ok-response"

# --------------------------------------------------------------------------
# Scripted Saa7ib turn responses (for the LLM-native interpreter / session)
# --------------------------------------------------------------------------
SAA7IB_TURN = (
    '{"voice": "Salam, friend. I read that late meal as a hosting completed — '
    'realms that have never tasted food tasted it through you.", '
    '"reading": {'
    '"surface_label": "a late-night meal", '
    '"hidden_reality": "hosting realms that have never tasted food", '
    '"symbols": ["diyafa", "sakina"], '
    '"structural_tags": ["[GHAFLAH_RISK]", "[HOSTING_ACTIVE]"], '
    '"constants": ["TAQWA"], '
    '"surahs_lit": [7, 39], '
    '"emotions": {"guilt": 0.6, "shukr": 0.2}, '
    '"entangled": {"tawbah_processor": 0.4, "ad_duha_processor": 0.2}, '
    '"drift": "drift", '
    '"ledger_note": "a meal that hosted realms; guilt entangled tawbah"}, '
    '"choices": [{"label": "Go deeper", "payload": "What is the hosting? Explain it."}], '
    '"handoff": null}'
)

SAA7IB_HANDOFF_TURN = (
    '{"voice": "This thread closes. I hand the lantern.", '
    '"reading": {"surface_label": "a shift", "surahs_lit": [], "drift": "steady"}, '
    '"choices": [], '
    '"handoff": {"name": "Nur as-Sabah", "reason": "the register shifted", '
    '"intro": "I am Saa7ib, named Nur as-Sabah — the light of the dawn watch."}}'
)

NOT_JSON = "the Friend's voice arrived as raw text without any structure at all"

SAA7IB_INTRO = "I am Saa7ib, the Friend. Peace be upon you who called me."


class FakeProvider:
    """A provider whose behavior is scripted via a list of outcomes."""

    name = "fake"
    weight = 1.0

    def __init__(self, behaviors=None, enabled=True, keys=None, name="fake"):
        self.behaviors = list(behaviors or [OK])
        self._enabled = enabled
        self.keys = keys
        self.name = name

    def is_enabled(self):
        return self._enabled

    def chat(self, messages=None, system=None, max_tokens=512, timeout=30.0):
        self.last_messages = messages
        self.last_system = system
        behavior = self.behaviors.pop(0) if len(self.behaviors) > 1 else self.behaviors[0]
        if behavior == "429":
            raise RateLimitedError(f"{self.name}: rate limited")
        if behavior == "5xx":
            raise ProviderUnavailableError(f"{self.name}: upstream error")
        if behavior == "shape":
            raise InvalidResponseError(f"{self.name}: bad shape")
        if behavior == "net":
            raise ProviderUnavailableError(f"{self.name}: network unreachable")
        return behavior  # literal text response


class FakeRouter:
    """A scripted router with a tiny behavior-switching ``chat``."""

    def __init__(self, responses=None, endpoint=True):
        self.responses = list(responses or [])
        self.endpoint = endpoint

    def has_endpoint(self):
        return self.endpoint

    def chat(self, messages=None, system=None, max_tokens=512):
        if not self.endpoint:
            raise NoEndpointConfiguredError("no endpoint configured")
        if self.responses:
            return self.responses.pop(0)
        system_text = system or ""
        content = messages[0]["content"] if messages else ""
        if "Forge controller" in system_text:
            return (
                '{"module_id": "late_binge_guard", "keywords": ["binge", "late", "night"], '
                '"surah_anchor": 113, "purpose": "intercept late-night excess"}'
            )
        if "Forge code generator" in system_text:
            return (
                "import re\n\n"
                "def register():\n"
                "    return {'id': 'late_binge_guard', 'keywords': ['binge', 'late', 'night'], "
                "'purpose': 'intercept late-night excess'}\n\n"
                "def process(text):\n"
                "    return {'detected': bool(re.search('late|binge|night', text.lower())), "
                "'guard': 'TAQWA'}\n"
            )
        if "30 existing vectors" in content:
            return '{"new_vector": null}'
        return "analysis-response"
