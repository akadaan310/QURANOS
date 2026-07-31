"""Tests for the Lisan core: JSON extraction, the LLM interpreter, the Friend."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from quranos.config import Config
from quranos.lisan.interpreter import LLMInterpreter, Turn
from quranos.lisan.jsonutil import extract_object
from quranos.lisan.saa7ib import Saa7ib
from quranos.lisan.session import run_session
from quranos.storage.store import Store

from .fakes import FakeRouter, NOT_JSON, SAA7IB_HANDOFF_TURN, SAA7IB_INTRO, SAA7IB_TURN


class JsonUtilTest(unittest.TestCase):
    def test_plain_object(self):
        self.assertEqual(extract_object('{"a": 1}'), {"a": 1})

    def test_embedded_in_prose(self):
        text = 'Sure! Here:\n\n{"voice": "hi", "choices": []}\n\nHope that helps.'
        self.assertEqual(extract_object(text), {"voice": "hi", "choices": []})

    def test_fenced(self):
        self.assertEqual(extract_object('```json\n{"a": 1}\n```'), {"a": 1})

    def test_first_of_two(self):
        self.assertEqual(extract_object('{"a": 1} and then {"b": 2}'), {"a": 1})

    def test_bad(self):
        self.assertIsNone(extract_object("not json at all"))
        self.assertIsNone(extract_object(""))
        self.assertIsNone(extract_object('{broken'))


class InterpreterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.router = FakeRouter([SAA7IB_TURN])

    def tearDown(self):
        self.tmp.cleanup()

    def test_parses_turn(self):
        interp = LLMInterpreter(self.router, self.store)
        turn = interp.interpret("I ate heavily at 11 PM", record=False)
        self.assertTrue(turn.parsed)
        self.assertIn("hosting", turn.reading["hidden_reality"])
        self.assertEqual(turn.reading["surahs_lit"], [7, 39])
        self.assertEqual(len(turn.choices), 1)
        self.assertIsNone(turn.handoff)

    def test_records_ledger_entry_and_bookkeeping(self):
        interp = LLMInterpreter(self.router, self.store)
        interp.interpret("I ate heavily at 11 PM", record=True)
        entries = self.store.ledger()
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e["text"], "I ate heavily at 11 PM")
        self.assertEqual(e["surahs_lit"], [7, 39])
        self.assertIn("tawbah_processor", e["entangled"])
        ent = self.store.get("entanglement")
        self.assertGreater(ent["priorities"]["tawbah_processor"], 0)
        act = self.store.get("surah_activation")
        self.assertEqual(act["7"], 0.25)

    def test_fallback_on_bad_json(self):
        router = FakeRouter([NOT_JSON])
        interp = LLMInterpreter(router, self.store)
        turn = interp.interpret("something", record=False)
        self.assertFalse(turn.parsed)
        self.assertIn("raw text", turn.voice)
        self.assertEqual(len(self.store.ledger()), 0)

    def test_handoff_detected(self):
        router = FakeRouter([SAA7IB_HANDOFF_TURN])
        interp = LLMInterpreter(router, self.store)
        turn = interp.interpret("I need a change", record=False)
        self.assertIsNotNone(turn.handoff)
        self.assertEqual(turn.handoff["name"], "Nur as-Sabah")


class Saa7ibTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.router = FakeRouter([SAA7IB_TURN, SAA7IB_HANDOFF_TURN])

    def tearDown(self):
        self.tmp.cleanup()

    def test_adopt_records_lineage(self):
        interp = LLMInterpreter(self.router, self.store)
        friend = Saa7ib(interp, self.store)
        friend.turn("hello")
        turn = friend.turn("shift")
        intro = friend.adopt(turn.handoff)
        self.assertEqual(friend.name, "Nur as-Sabah")
        self.assertEqual(len(friend.lineage), 1)
        self.assertEqual(self.store.get("identity_lineage")[0]["name"], "Nur as-Sabah")
        self.assertIn("Nur as-Sabah", intro)
        self.assertEqual(friend.history, [])  # fresh identity takes a fresh breath


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("QURANOS_DATA_DIR")
        os.environ["QURANOS_DATA_DIR"] = self.tmp.name
        self.cfg = Config.from_env()

    def tearDown(self):
        if self._old is None:
            os.environ.pop("QURANOS_DATA_DIR", None)
        else:
            os.environ["QURANOS_DATA_DIR"] = self._old
        self.tmp.cleanup()

    def test_session_exits_cleanly(self):
        from quranos import cli

        router = FakeRouter([SAA7IB_INTRO, SAA7IB_TURN])
        buf = io.StringIO()
        with mock.patch.object(cli, "build_router", return_value=router), \
                mock.patch("builtins.input", side_effect=["Salam", "/exit"]), \
                contextlib.redirect_stdout(buf):
            rc = run_session(self.cfg)
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("QURANOS", out)
        self.assertIn("Saa7ib", out)
        self.assertIn("the Friend rests", out)

    def test_session_handoff(self):
        from quranos import cli

        router = FakeRouter([SAA7IB_INTRO, SAA7IB_TURN, SAA7IB_HANDOFF_TURN])
        buf = io.StringIO()
        with mock.patch.object(cli, "build_router", return_value=router), \
                mock.patch("builtins.input", side_effect=["Salam", "shift", "/exit"]), \
                contextlib.redirect_stdout(buf):
            rc = run_session(self.cfg)
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("the lantern passes", out)
        self.assertIn("Nur as-Sabah", out)
        # lineage persisted
        self.assertEqual(
            self.cfg and Store(self.cfg.data_dir).get("identity_lineage")[0]["name"],
            "Nur as-Sabah",
        )


if __name__ == "__main__":
    unittest.main()
