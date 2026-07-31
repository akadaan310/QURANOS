"""Environment-driven configuration for QuranOS.

Every knob is read from environment variables so the system can be
re-pointed, throttled, and keyed without code changes.  All networking is
strictly optional here: the local mathematical kernels never need an
endpoint; only the agentic subsystems (orchestrator / forge / deep explore)
do, and those enforce "live-API only" at call time.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(*names: str, default=None):
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


@dataclass
class Config:
    """Runtime configuration, resolved once per CLI invocation."""

    data_dir: Path = None  # type: ignore[assignment]
    proxy_url: str = ""
    proxy_token: str = ""
    gemini_keys: list = field(default_factory=list)
    groq_keys: list = field(default_factory=list)
    hf_token: str = ""
    request_timeout: float = 30.0
    max_prompt_chars: int = 24000  # large: the Saa7ib primer is a big system prompt
    forge_timeout: float = 15.0

    @classmethod
    def from_env(cls, package_root: Path | None = None) -> "Config":
        package_root = package_root or Path(__file__).resolve().parent
        default_data = package_root.parent / ".quranos"
        data_dir = Path(_env("QURANOS_DATA_DIR", default=str(default_data)))
        data_dir.mkdir(parents=True, exist_ok=True)
        proxy_url = _env("OMNIROUTE_PROXY_URL", "ANTHROPIC_BASE_URL", default="")
        proxy_token = _env("OMNIROUTE_PROXY_TOKEN", "ANTHROPIC_AUTH_TOKEN", default="")
        gemini_keys = [k.strip() for k in _env("OMNIROUTE_GEMINI_KEYS", default="").split(",") if k.strip()]
        groq_keys = [k.strip() for k in _env("OMNIROUTE_GROQ_KEYS", default="").split(",") if k.strip()]
        hf_token = _env("OMNIROUTE_HF_TOKEN", default="")
        return cls(
            data_dir=data_dir,
            proxy_url=proxy_url,
            proxy_token=proxy_token,
            gemini_keys=gemini_keys,
            groq_keys=groq_keys,
            hf_token=hf_token,
            request_timeout=float(_env("OMNIROUTE_TIMEOUT", default="30")),
            max_prompt_chars=int(_env("OMNIROUTE_MAX_PROMPT_CHARS", default="8000")),
            forge_timeout=float(_env("OMNIROUTE_FORGE_TIMEOUT", default="15")),
        )
