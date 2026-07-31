"""CLI smoke tests (local commands only — no live endpoints required)."""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from quranos.cli import main


def run_cli_logged(*argv) -> tuple[int, str]:
    """Run a CLI command that needs the Friend's endpoint, with a scripted router.

    ``log`` is now LLM-interpreted; these smoke tests feed it a canned turn so
    they stay offline and deterministic.
    """
    from quranos import cli
    from .fakes import FakeRouter, SAA7IB_TURN

    buf = io.StringIO()
    router = FakeRouter([SAA7IB_TURN])
    try:
        with mock.patch.object(cli, "build_router", return_value=router), \
                contextlib.redirect_stdout(buf):
            rc = main(list(argv))
    except SystemExit as e:  # argparse's --version / error() paths
        rc = e.code if isinstance(e.code, int) else 2
    return rc, buf.getvalue()


class CLITestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old_data_dir = os.environ.get("QURANOS_DATA_DIR")
        os.environ["QURANOS_DATA_DIR"] = self.tmp.name

    def tearDown(self):
        if self._old_data_dir is None:
            os.environ.pop("QURANOS_DATA_DIR", None)
        else:
            os.environ["QURANOS_DATA_DIR"] = self._old_data_dir
        self.tmp.cleanup()

    def run_cli(self, *argv) -> tuple[int, str]:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = main(list(argv))
        except SystemExit as e:  # argparse's --version / error() paths
            rc = e.code if isinstance(e.code, int) else 2
        return rc, buf.getvalue()

    def test_version(self):
        rc, out = self.run_cli("--version")
        self.assertEqual(rc, 0)
        self.assertIn("quranos", out)

    def test_vectors_lists_30(self):
        rc, out = self.run_cli("vectors")
        self.assertEqual(rc, 0)
        self.assertIn("AL-PORTAL", out)
        self.assertIn("AL-MUJRIMUN_SIMAHUM", out)

    def test_vectors_json(self):
        rc, out = self.run_cli("vectors", "--json")
        self.assertEqual(rc, 0)
        import json
        data = json.loads(out)
        self.assertEqual(len(data), 30)

    def test_log_writes_state(self):
        rc, out = run_cli_logged("log", "I ate heavily at 11 PM", "--emotion", "guilt:0.6")
        self.assertEqual(rc, 0)
        self.assertIn("KITABUN MARQUM", out)
        self.assertTrue((Path(self.tmp.name) / "state.json").exists())

    def test_kitab_after_log(self):
        run_cli_logged("log", "skipped my morning routine", "--tags", "routine")
        rc, out = self.run_cli("kitab")
        self.assertEqual(rc, 0)
        self.assertIn("morning routine", out)

    def test_state(self):
        rc, out = self.run_cli("state")
        self.assertEqual(rc, 0)
        self.assertIn("HIERARCHICAL INFINITE AUTOMATA", out)
        self.assertIn("surah roots : 114", out)

    def test_entangle(self):
        rc, out = self.run_cli("entangle", "grief", "--magnitude", "0.9")
        self.assertEqual(rc, 0)
        self.assertIn("ad_duha_processor", out)

    def test_scan(self):
        run_cli_logged("log", "I ate heavily at 11 PM")
        rc, out = self.run_cli("scan", "AL-MUTAFFIFIN")
        self.assertEqual(rc, 0)
        self.assertIn("STRUCTURAL SCAN", out)

    def test_unknown_command(self):
        rc, out = self.run_cli("nonsense")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
