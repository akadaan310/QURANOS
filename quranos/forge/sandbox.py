"""Sandboxed execution harness for the self-building loop.

Generated modules are executed in an isolated subprocess with a hard
timeout.  A module only passes if it honors the contract:

    register()  -> dict   (must include an "id")
    process(text) -> dict (any JSON-serializable output)

The sandbox never imports QuranOS internals; it is a pure, portable,
standard-library-only unit — exactly what hot-swapping into the operating
directory requires.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SandboxResult:
    ok: bool
    stdout: str = ""
    stderr: str = ""
    exit_code: int = -1
    output: dict = field(default_factory=dict)
    error: str = ""


def _extract_json_line(text: str, marker: str):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(marker):
            try:
                return json.loads(line[len(marker):])
            except json.JSONDecodeError:
                return None
    return None


def run_sandbox(script: str, input_text: str, timeout: float = 15.0) -> SandboxResult:
    """Execute generated code against real input; return the contract results."""
    with tempfile.TemporaryDirectory(prefix="quranos_forge_") as tmp:
        module_path = Path(tmp) / "module.py"
        module_path.write_text(script, encoding="utf-8")
        escaped = str(module_path).replace("\\", "\\\\").replace("'", "\\'")
        runner = (
            "import importlib.util, json, sys\n"
            f"spec = importlib.util.spec_from_file_location('m', r'{escaped}')\n"
            "m = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(m)\n"
            "text = sys.argv[1]\n"
            "print('__REGISTER__', json.dumps(m.register()))\n"
            "print('__PROCESS__', json.dumps(m.process(text)))\n"
        )
        try:
            proc = subprocess.run(
                [sys.executable, "-c", runner, input_text],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tmp,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(ok=False, error=f"timeout after {timeout:.1f}s")

        if proc.returncode != 0:
            return SandboxResult(
                ok=False, exit_code=proc.returncode,
                stdout=proc.stdout, stderr=proc.stderr,
                error=proc.stderr[-2000:] or proc.stdout[-2000:],
            )

        registered = _extract_json_line(proc.stdout, "__REGISTER__")
        processed = _extract_json_line(proc.stdout, "__PROCESS__")
        if not isinstance(registered, dict) or not registered.get("id"):
            return SandboxResult(
                ok=False, exit_code=proc.returncode,
                stdout=proc.stdout, stderr=proc.stderr,
                error="contract not honored: register() must return a dict with an 'id'",
            )
        if not isinstance(processed, dict):
            return SandboxResult(
                ok=False, exit_code=proc.returncode,
                stdout=proc.stdout, stderr=proc.stderr,
                error="contract not honored: process(text) must return a dict",
            )
        return SandboxResult(
            ok=True, stdout=proc.stdout, exit_code=proc.returncode,
            output={"register": registered, "process": processed},
        )
