"""The Omniroute orchestrator.

Dynamically load-balances, throttles, and swaps requests across multiple
free-tier endpoints, with graceful failovers, rate-limit back-offs, and
automatic prompt truncation to survive strict TPM/RPM limits.

Live-API only: if no provider is configured, ``chat`` raises
:class:`NoEndpointConfiguredError` — the agentic subsystems refuse cleanly
instead of pretending to reason.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from .compression import truncate_prompt
from .providers import Provider, ProviderError, ProviderUnavailableError, RateLimitedError


class NoEndpointConfiguredError(RuntimeError):
    """Raised when the orchestrator has zero enabled providers."""


@dataclass
class _KeySlot:
    key: str | None
    cooldown_until: float = 0.0
    failures: int = 0


class Router:
    def __init__(self, providers: list[Provider] | None = None,
                 max_prompt_chars: int = 8000, request_timeout: float = 30.0) -> None:
        self.providers = providers or []
        self.max_prompt_chars = max_prompt_chars
        self.request_timeout = request_timeout
        self._lock = threading.Lock()
        self._rr_index = 0
        self._slots: dict[tuple[str, str | None], _KeySlot] = {}
        self.stats = {
            "requests": 0,
            "failures": 0,
            "last_provider": None,
            "failover_chain": [],
        }
        self._init_slots()

    # -- setup -------------------------------------------------------------
    def _init_slots(self) -> None:
        for p in self.providers:
            keys = getattr(p, "keys", None)
            if keys:
                for k in keys:
                    self._slots[(p.name, k)] = _KeySlot(k)
            else:
                self._slots[(p.name, None)] = _KeySlot(None)

    def enabled(self) -> list[Provider]:
        return [p for p in self.providers if p.is_enabled()]

    def has_endpoint(self) -> bool:
        return bool(self.enabled())

    # -- orchestration -----------------------------------------------------
    def chat(self, messages: list[dict], system: str | None = None, max_tokens: int = 512) -> str:
        enabled = self.enabled()
        if not enabled:
            raise NoEndpointConfiguredError(
                "No LLM endpoint is configured. Set OMNIROUTE_PROXY_URL / OMNIROUTE_GEMINI_KEYS / "
                "OMNIROUTE_GROQ_KEYS / OMNIROUTE_HF_TOKEN (or ANTHROPIC_BASE_URL) to enable the router."
            )

        # Budget-compress every message before it leaves the OS.
        budget = self.max_prompt_chars
        if system:
            budget = max(0, budget - len(system))
        msgs = [dict(m, content=truncate_prompt(m.get("content", ""), budget)) for m in messages]

        backoff = 0.3
        last_error: ProviderError | None = None
        attempts = 0
        max_attempts = max(6, len(enabled) * 4)
        while attempts < max_attempts:
            provider = self._pick_provider()
            attempts += 1
            try:
                text = provider.chat(msgs, system=system, max_tokens=max_tokens,
                                     timeout=self.request_timeout)
                self._mark_ok(provider)
                self.stats["requests"] += 1
                self.stats["last_provider"] = provider.name
                return text
            except RateLimitedError as e:
                self._mark_ratelimited(provider, backoff)
                backoff = min(backoff * 2, 8.0)
                last_error = e
                time.sleep(backoff * 0.3)
            except ProviderUnavailableError as e:
                self._mark_failure(provider)
                self.stats["failover_chain"].append(provider.name)
                last_error = e
            except ProviderError as e:
                self._mark_failure(provider)
                last_error = e

        self.stats["failures"] += 1
        raise ProviderError(
            f"All providers failed after {attempts} attempts"
            + (f": {last_error}" if last_error else "")
        ) from last_error

    # -- load balancing ----------------------------------------------------
    def _pick_provider(self) -> Provider:
        now = time.time()
        with self._lock:
            enabled = [p for p in self.enabled() if not self._cooling(p, now)]
            if not enabled:
                enabled = self.enabled()  # everyone cooling -> best effort
            total = sum(self._weight(p) for p in enabled)
            n = self._rr_index % max(1, total)
            self._rr_index += 1
            for p in enabled:
                w = self._weight(p)
                if n < w:
                    return p
                n -= w
            return enabled[0]

    @staticmethod
    def _weight(p: Provider) -> int:
        return max(1, int(getattr(p, "weight", 1.0) * 10))

    def _cooling(self, p: Provider, now: float) -> bool:
        keys = getattr(p, "keys", None)
        pool = keys if keys else [None]
        slots = [self._slots.get((p.name, k)) for k in pool]
        return all(slot is not None and slot.cooldown_until > now for slot in slots)

    # -- health tracking ---------------------------------------------------
    def _mark_ok(self, p: Provider) -> None:
        for k in self._provider_keys(p):
            slot = self._slots.get((p.name, k))
            if slot:
                slot.cooldown_until = 0.0
                slot.failures = 0

    def _mark_ratelimited(self, p: Provider, backoff: float) -> None:
        for k in self._provider_keys(p):
            slot = self._slots.get((p.name, k))
            if slot:
                slot.failures += 1
                slot.cooldown_until = time.time() + backoff

    def _mark_failure(self, p: Provider) -> None:
        for k in self._provider_keys(p):
            slot = self._slots.get((p.name, k))
            if slot:
                slot.failures += 1

    @staticmethod
    def _provider_keys(p: Provider) -> list:
        keys = getattr(p, "keys", None)
        return keys if keys else [None]

    # -- inspection --------------------------------------------------------
    def status(self) -> dict:
        enabled = [p.name for p in self.enabled()]
        cooling = [name for (name, _k), slot in self._slots.items() if slot.cooldown_until > time.time()]
        return {
            "enabled": enabled,
            "cooling": sorted(set(cooling)),
            "stats": dict(self.stats),
        }
