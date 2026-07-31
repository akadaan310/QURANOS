"""Provider adapters for the Omniroute orchestrator.

Each adapter wraps one free-tier LLM endpoint behind a single ``chat``
interface.  Adapters are *live-API only*: none of them simulate a model.
If an adapter is enabled but its endpoint is unreachable, it raises a typed
error the router can fail over on.

The OmnirouteProxy is the auto-enabled default: it speaks the Anthropic
messages protocol to whatever ``OMNIROUTE_PROXY_URL`` /
``ANTHROPIC_BASE_URL`` points at (e.g. the local omniroute proxy).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class ProviderError(Exception):
    """Generic provider failure."""


class RateLimitedError(ProviderError):
    """HTTP 429 — the provider asked us to back off."""


class ProviderUnavailableError(ProviderError):
    """Connection failure / 5xx — the provider is temporarily down."""


class InvalidResponseError(ProviderError):
    """The endpoint answered with an unexpected shape."""


class Provider:
    name = "base"
    weight = 1.0

    def is_enabled(self) -> bool:
        return False

    def chat(self, messages: list[dict], system: str | None = None,
             max_tokens: int = 512, timeout: float = 30.0) -> str:
        raise NotImplementedError

    # -- shared HTTP -------------------------------------------------------
    def _http_json(self, url: str, payload: dict, headers: dict, timeout: float) -> dict | list:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise RateLimitedError(f"{self.name}: rate limited (HTTP 429)") from e
            if e.code >= 500:
                raise ProviderUnavailableError(f"{self.name}: upstream error (HTTP {e.code})") from e
            body = e.read().decode("utf-8", "replace")[:300]
            raise ProviderError(f"{self.name}: HTTP {e.code}: {body}") from e
        except urllib.error.URLError as e:
            raise ProviderUnavailableError(f"{self.name}: network unreachable: {e.reason}") from e


def first_text_block(content) -> str | None:
    """First ``text`` payload in an Anthropic ``content`` block list.

    Proxies commonly emit ``thinking`` blocks *before* the final ``text``
    block; reading ``content[0]["text"]`` would crash.  Scan for the first
    block that actually carries text.  Also tolerates a plain-string
    ``content``.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                return block["text"]
    return None


class OmnirouteProxy(Provider):
    """Anthropic messages protocol → the local/proxied omniroute endpoint."""

    name = "omniroute-proxy"
    weight = 2.0

    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def is_enabled(self) -> bool:
        return bool(self.base_url)

    def chat(self, messages, system=None, max_tokens=512, timeout=30.0) -> str:
        payload = {"model": "auto/best-free", "max_tokens": max_tokens, "messages": messages}
        if system:
            payload["system"] = system
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
            "x-api-key": self.token,
            "anthropic-version": "2023-06-01",
        }
        data = self._http_json(f"{self.base_url}/v1/messages", payload, headers, timeout)
        text = first_text_block(data.get("content"))
        if text is None:
            raise InvalidResponseError(f"{self.name}: unexpected response shape")
        return text


class GeminiFlash(Provider):
    """Google AI Studio — Gemini Flash, free-tier high-throughput."""

    name = "gemini-flash"
    weight = 1.0

    def __init__(self, keys: list[str]) -> None:
        self.keys = keys

    def is_enabled(self) -> bool:
        return bool(self.keys)

    def chat(self, messages, system=None, max_tokens=512, timeout=30.0) -> str:
        key = self.keys[0]
        parts = []
        if system:
            parts.append({"text": system})
        for m in messages:
            parts.append({"text": f"{m['role'].upper()}: {m['content']}"})
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.0-flash:generateContent?key={key}"
        )
        payload = {"contents": [{"role": "user", "parts": parts}]}
        data = self._http_json(url, payload, {"Content-Type": "application/json"}, timeout)
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            raise InvalidResponseError(f"{self.name}: unexpected response shape") from None


class GroqLlama(Provider):
    """Groq — Llama 3.3, high-throughput for intensive HIA/SCFG loops."""

    name = "groq-llama"
    weight = 1.5

    def __init__(self, keys: list[str]) -> None:
        self.keys = keys

    def is_enabled(self) -> bool:
        return bool(self.keys)

    def chat(self, messages, system=None, max_tokens=512, timeout=30.0) -> str:
        key = self.keys[0]
        body = ([{"role": "system", "content": system}] if system else []) + list(messages)
        url = "https://api.groq.com/openai/v1/chat/completions"
        payload = {"model": "llama-3.3-70b-versatile", "messages": body, "max_tokens": max_tokens}
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        data = self._http_json(url, payload, headers, timeout)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise InvalidResponseError(f"{self.name}: unexpected response shape") from None


class HFInference(Provider):
    """Hugging Face Inference API — real-time Wali/supervisor oversight."""

    name = "hf-inference"
    weight = 1.0

    def __init__(self, token: str, model: str = "meta-llama/Llama-3.1-8B-Instruct") -> None:
        self.token = token
        self.model = model

    def is_enabled(self) -> bool:
        return bool(self.token)

    def chat(self, messages, system=None, max_tokens=512, timeout=30.0) -> str:
        prompt = (system or "")
        for m in messages:
            prompt += f"\n{m['role']}: {m['content']}"
        prompt += "\nassistant:"
        url = f"https://api-inference.huggingface.co/models/{self.model}"
        payload = {"inputs": prompt, "parameters": {"max_new_tokens": max_tokens}}
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        data = self._http_json(url, payload, headers, timeout)
        try:
            if isinstance(data, list):
                return data[0].get("generated_text", "")
            return str(data)
        except (KeyError, IndexError, TypeError):
            raise InvalidResponseError(f"{self.name}: unexpected response shape") from None
