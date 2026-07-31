"""Tests for the Omniroute router and the Forge self-building loop."""
import json
import tempfile
import unittest
from pathlib import Path

from quranos.forge.forge import Forge
from quranos.forge.sandbox import run_sandbox
from quranos.orbiter.providers import ProviderError
from quranos.orbiter.router import NoEndpointConfiguredError, Router
from quranos.storage.store import Store

from .fakes import FakeProvider, FakeRouter

OK_MODULE = (
    "def register():\n"
    "    return {'id': 'ok_module', 'keywords': ['test']}\n"
    "def process(text):\n"
    "    return {'handled': text[:5]}\n"
)


class TestRouter(unittest.TestCase):
    def test_no_endpoint_raises(self):
        router = Router([])
        with self.assertRaises(NoEndpointConfiguredError):
            router.chat([{"role": "user", "content": "hi"}])

    def test_has_endpoint(self):
        self.assertFalse(Router([]).has_endpoint())
        self.assertTrue(Router([FakeProvider()]).has_endpoint())

    def test_disabled_provider_counts_as_no_endpoint(self):
        router = Router([FakeProvider(enabled=False)])
        with self.assertRaises(NoEndpointConfiguredError):
            router.chat([{"role": "user", "content": "hi"}])

    def test_ok_call(self):
        router = Router([FakeProvider([OK])])
        self.assertEqual(router.chat([{"role": "user", "content": "hi"}]), OK)
        self.assertEqual(router.stats["requests"], 1)
        self.assertEqual(router.stats["last_provider"], "fake")

    def test_failover_on_5xx(self):
        router = Router([FakeProvider(["5xx", OK])])
        self.assertEqual(router.chat([{"role": "user", "content": "hi"}]), OK)
        self.assertIn("fake", router.stats["failover_chain"])

    def test_rate_limit_backoff_then_ok(self):
        router = Router([FakeProvider(["429", OK])])
        self.assertEqual(router.chat([{"role": "user", "content": "hi"}]), OK)
        self.assertEqual(router.stats["failures"], 0)

    def test_all_fail_raises(self):
        router = Router([FakeProvider(["5xx"])])
        with self.assertRaises(ProviderError):
            router.chat([{"role": "user", "content": "hi"}])

    def test_prompt_compression_bound(self):
        huge = "x" * 50_000
        provider = FakeProvider()
        router = Router([provider], max_prompt_chars=1000)
        router.chat([{"role": "user", "content": huge}])
        sent = provider.last_messages[0]["content"]
        self.assertLessEqual(len(sent), 1000)
        self.assertIn("compressed", sent)

    def test_status_shape(self):
        router = Router([FakeProvider()])
        status = router.status()
        self.assertIn("fake", status["enabled"])


class TestSandbox(unittest.TestCase):
    def test_pass_honors_contract(self):
        result = run_sandbox(OK_MODULE, "hello world")
        self.assertTrue(result.ok)
        self.assertEqual(result.output["register"]["id"], "ok_module")
        self.assertEqual(result.output["process"]["handled"], "hello")

    def test_fail_on_bad_contract(self):
        script = "def register():\n    return {}\ndef process(text):\n    return []\n"
        result = run_sandbox(script, "x")
        self.assertFalse(result.ok)

    def test_fail_on_exception(self):
        script = "def register():\n    return {'id': 'x'}\ndef process(text):\n    raise RuntimeError('boom')\n"
        result = run_sandbox(script, "x")
        self.assertFalse(result.ok)

    def test_timeout(self):
        script = (
            "import time\n"
            "def register():\n    return {'id': 'x'}\n"
            "def process(text):\n    time.sleep(30)\n    return {}\n"
        )
        result = run_sandbox(script, "x", timeout=0.5)
        self.assertFalse(result.ok)
        self.assertIn("timeout", result.error)


class TestForge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.custom = Path(self.tmp.name) / "custom"

    def tearDown(self):
        self.tmp.cleanup()

    def test_forges_module_and_hot_swaps(self):
        forge = Forge(self.store, FakeRouter(), custom_dir=self.custom, timeout=10)
        result = forge.run("late night binge spiral")
        self.assertEqual(result["status"], "forged")
        self.assertEqual(result["module"], "late_binge_guard")
        target = self.custom / "late_binge_guard.py"
        self.assertTrue(target.exists())
        manifest = json.loads((self.custom / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("late_binge_guard", manifest)
        self.assertIn("binge", manifest["late_binge_guard"]["keywords"])

    def test_second_run_is_existing(self):
        forge = Forge(self.store, FakeRouter(), custom_dir=self.custom, timeout=10)
        forge.run("late night binge spiral")
        result = forge.run("another late-night binge")
        self.assertEqual(result["status"], "existing")

    def test_refuses_without_endpoint(self):
        forge = Forge(self.store, FakeRouter(endpoint=False), custom_dir=self.custom)
        with self.assertRaises(NoEndpointConfiguredError):
            forge.run("some scenario")

    def test_staged_on_test_failure(self):
        class BadGenerator(FakeRouter):
            def chat(self, messages=None, system=None, max_tokens=512):
                if "Forge controller" in (system or ""):
                    return '{"module_id": "bad", "keywords": ["bad"], "surah_anchor": 1}'
                return "def register():\n    return {'id': 'bad'}\ndef process(text):\n    return []\n"

        forge = Forge(self.store, BadGenerator(), custom_dir=self.custom, timeout=10)
        result = forge.run("bad scenario here")
        self.assertEqual(result["status"], "test_failed")
        staged = Path(result["staged"])
        self.assertTrue(staged.exists())

    def test_generate_vector_module(self):
        vector = {"id": "NEW-LENS", "name": "The New Lens", "formula": "x", "template": "y"}
        path = Forge.generate_vector_module(vector, 31, custom_dir=self.custom)
        self.assertTrue(path.exists())
        text = path.read_text(encoding="utf-8")
        self.assertIn("NEW-LENS", text)
        self.assertIn("vector_31", path.name)


if __name__ == "__main__":
    unittest.main()
