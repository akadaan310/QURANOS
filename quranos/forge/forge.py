"""THE FORGE — the self-building loop.

When the user presents a real-world scenario the OS has no processor for,
the Forge:

    1. classifies the scenario into a module specification (via the router),
    2. generates a fresh, portable Python module,
    3. stages and sandbox-tests it against the scenario text,
    4. on success, hot-swaps it into ``custom/`` and updates the manifest,
    5. on failure, leaves the staged copy + traceback for inspection.

The Forge is an agentic subsystem: it requires a live endpoint and refuses
cleanly otherwise.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from ..orbiter.router import NoEndpointConfiguredError
from ..storage.store import Store
from .sandbox import run_sandbox


class Forge:
    def __init__(self, store: Store, router, custom_dir: str | Path | None = None,
                 timeout: float = 15.0) -> None:
        self.store = store
        self.router = router
        self.timeout = timeout
        self.custom_dir = Path(custom_dir) if custom_dir else Path(__file__).resolve().parent.parent / "custom"
        self.custom_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.custom_dir / "manifest.json"
        self.manifest = self._load_manifest()

    # -- manifest ----------------------------------------------------------
    def _load_manifest(self) -> dict:
        if self.manifest_path.exists():
            try:
                return json.loads(self.manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return {}
        return {}

    def _save_manifest(self) -> None:
        self.manifest_path.write_text(
            json.dumps(self.manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # -- dispatch ----------------------------------------------------------
    def handles(self, scenario: str) -> str | None:
        """Do we already have a forged module for this scenario?"""
        low = scenario.lower()
        for module_id, entry in self.manifest.items():
            if any(kw in low for kw in entry.get("keywords", [])):
                return module_id
        return None

    def run(self, scenario: str, max_tokens: int = 900) -> dict:
        if not self.router.has_endpoint():
            raise NoEndpointConfiguredError(
                "The Forge is an agentic subsystem and requires a live LLM endpoint. "
                "Configure OMNIROUTE_PROXY_URL (or OMNIROUTE_GEMINI_KEYS / OMNIROUTE_GROQ_KEYS) "
                "and retry."
            )

        existing = self.handles(scenario)
        if existing:
            return {"status": "existing", "module": existing, "scenario": scenario}

        spec = self._classify(scenario, max_tokens)
        if not spec or not spec.get("module_id"):
            return {"status": "not_evolvable", "scenario": scenario,
                    "reason": "scenario could not be classified into a module spec"}

        script = self._generate(spec, scenario, max_tokens)
        if not script:
            return {"status": "generate_failed", "scenario": scenario}

        staged = self._stage(spec["module_id"], script)
        result = run_sandbox(script, scenario, timeout=self.timeout)
        if not result.ok:
            return {"status": "test_failed", "scenario": scenario,
                    "staged": str(staged), "error": result.error[:800]}

        self._hot_swap(spec["module_id"], script, spec)
        return {"status": "forged", "module": spec["module_id"], "scenario": scenario,
                "sandbox": result.output}

    # -- stages ------------------------------------------------------------
    def _classify(self, scenario: str, max_tokens: int) -> dict | None:
        system = (
            "You are the Forge controller of QuranOS. Given a real-world scenario the OS lacks "
            "a processor for, produce a module specification. Reply ONLY with JSON: "
            '{"module_id": "kebab-case-id", "keywords": ["..."], "surah_anchor": <number>, "purpose": "..."}'
        )
        user = f"Scenario: {scenario}\nClassify this scenario into a new processing module specification."
        text = self.router.chat([{"role": "user", "content": user}], system=system, max_tokens=max_tokens)
        return self._parse_json(text)

    def _generate(self, spec: dict, scenario: str, max_tokens: int) -> str | None:
        system = (
            "You are the Forge code generator of QuranOS. Write ONE self-contained Python module. "
            "It must define register() -> dict (with keys id, keywords, purpose) and "
            "process(text) -> dict (any JSON-serializable output). Use ONLY the standard library. "
            "Do NOT import quranos internals. Reply with ONLY the Python code, no markdown fences."
        )
        user = (
            f"Module spec: {json.dumps(spec)}\n"
            f"Scenario to handle: {scenario}\nGenerate the module code now."
        )
        text = self.router.chat([{"role": "user", "content": user}], system=system, max_tokens=max_tokens)
        code = self._extract_code(text)
        return code or None

    # -- file plumbing -----------------------------------------------------
    @staticmethod
    def _extract_code(text: str) -> str:
        fenced = re.search(r"```(?:python)?\s*(.*?)```", text, re.S)
        if fenced:
            return fenced.group(1).strip()
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.startswith(("import ", "from ", "def ", "class ")):
                return "\n".join(lines[i:]).strip()
        return text.strip()

    @staticmethod
    def _parse_json(text: str) -> dict | None:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None

    def _stage(self, module_id: str, script: str) -> Path:
        staged = self.custom_dir / "staging"
        staged.mkdir(parents=True, exist_ok=True)
        path = staged / f"{module_id}.py"
        path.write_text(script, encoding="utf-8")
        return path

    def _hot_swap(self, module_id: str, script: str, spec: dict) -> None:
        target = self.custom_dir / f"{module_id}.py"
        target.write_text(script, encoding="utf-8")
        self.manifest[module_id] = {
            "id": module_id,
            "keywords": spec.get("keywords", []),
            "surah_anchor": spec.get("surah_anchor"),
            "purpose": spec.get("purpose", ""),
            "forged_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self._save_manifest()

    # -- vector module generation ------------------------------------------
    @staticmethod
    def generate_vector_module(vector: dict, index: int,
                               custom_dir: str | Path | None = None) -> Path:
        """Write a navigation-vector processing module into custom/vectors/."""
        base = Path(custom_dir) if custom_dir else Path(__file__).resolve().parent.parent / "custom"
        vectors_dir = base / "vectors"
        vectors_dir.mkdir(parents=True, exist_ok=True)
        vector_id = vector["id"]
        code = (
            '"""Auto-generated navigation vector #%d — %s."""\n'
            "VECTOR = %s\n\n"
            "def register():\n"
            "    return VECTOR\n\n"
            "def process(text):\n"
            '    return {\"vector\": %r, \"formula\": VECTOR.get(\"formula\", \"\"), \"input\": text[:200]}\n'
            % (index, vector_id, json.dumps(vector, ensure_ascii=False, indent=4), vector_id)
        )
        path = vectors_dir / f"vector_{index}_{vector_id.lower()}.py"
        path.write_text(code, encoding="utf-8")
        return path
