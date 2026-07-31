"""Tests for the hypergraph, entanglement, and interpreter engine."""
import tempfile
import unittest
from pathlib import Path

from quranos.engine.entanglement import ENTANGLEMENT_PAIRS, SUBSYSTEMS, StateMatrix
from quranos.engine.hypergraph import HyperGraph, qnode
from quranos.engine.interpreter import LifeInterpreter
from quranos.storage.store import Store


class TestHyperGraph(unittest.TestCase):
    def setUp(self):
        self.graph = HyperGraph()

    def test_ingest_creates_hyperedge(self):
        mem = self.graph.ingest("late night excess", ["q:7:31", "q:55:9"])
        self.assertIn(mem, self.graph.nodes)
        self.assertEqual(len(self.graph.edges), 1)
        self.assertEqual(len(self.graph.edges[0].nodes), 3)

    def test_propagate_lights_verses(self):
        mem = self.graph.ingest("pride spiral", ["q:104:1", "q:55:9", "q:2:261"])
        lit = self.graph.lit_verses([mem])
        self.assertIn("104:1", lit)
        self.assertIn("55:9", lit)

    def test_propagation_decays(self):
        self.graph.ingest("grief", ["q:93:1"])
        mem = self.graph.ingest("grief", ["q:93:1"])
        act = self.graph.propagate([mem], steps=1, decay=0.5)
        verse = act.get("q:93:1", 0.0)
        self.assertGreater(verse, 0.0)
        self.assertLessEqual(verse, 1.0)

    def test_roundtrip_serialization(self):
        self.graph.ingest("event", ["q:1:1"])
        data = self.graph.to_dict()
        clone = HyperGraph.from_dict(data)
        self.assertEqual(len(clone.edges), len(self.graph.edges))
        self.assertEqual(clone.nodes, self.graph.nodes)


class TestStateMatrix(unittest.TestCase):
    def test_spike_grief_entangles_ad_duha(self):
        matrix = StateMatrix()
        ripple = matrix.spike("grief", 0.8)
        self.assertIn("ad_duha_processor", ripple)
        self.assertGreater(matrix.priorities["ad_duha_processor"], 0)

    def test_spike_pride_de_prioritizes_mizan(self):
        matrix = StateMatrix()
        matrix.spike("pride", 1.0)
        self.assertLess(matrix.priorities["mizan_processor"], 0)

    def test_unknown_emotion_is_noop(self):
        matrix = StateMatrix()
        self.assertEqual(matrix.spike("unknown-emotion"), {})

    def test_every_emotion_maps_to_real_subsystem(self):
        for emotion, pairs in ENTANGLEMENT_PAIRS.items():
            for sub, _factor in pairs:
                self.assertIn(sub, SUBSYSTEMS, f"{emotion} -> {sub}")

    def test_top_ranks(self):
        matrix = StateMatrix()
        matrix.spike("grief", 1.0)
        matrix.spike("anxiety", 1.0)
        top = matrix.top(2)
        self.assertEqual(len(top), 2)
        self.assertGreaterEqual(top[0][1], top[1][1])

    def test_decay(self):
        matrix = StateMatrix()
        matrix.spike("grief", 1.0)
        before = matrix.priorities["ad_duha_processor"]
        matrix.decay(rate=0.5)
        after = matrix.priorities["ad_duha_processor"]
        self.assertLess(after, before)


class TestInterpreter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.interp = LifeInterpreter(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_process_negative_event(self):
        entry = self.interp.process("I ate heavily at 11 PM", emotions={"guilt": 0.6})
        self.assertEqual(entry["tokens"], ["excess"])
        self.assertLess(entry["wfst"]["weight"], 0)
        self.assertIn("[GHAFLAH_RISK]", entry["wfst"]["outputs"])
        self.assertIn("7", [str(s) for s in entry["surahs"]])  # Al-A'raf 7:31
        self.assertIn("39", [str(s) for s in entry["surahs"]])  # Az-Zumar (guilt)

    def test_process_positive_event(self):
        entry = self.interp.process("I prayed and felt gratitude", emotions={"gratitude": 0.7})
        self.assertIn("[TAQWA_ACTIVE]", entry["wfst"]["outputs"])
        self.assertGreater(entry["wfst"]["weight"], 0)
        self.assertIn("[MIZAN]", entry["scfg"]["constants"])
        self.assertIn("14", [str(s) for s in entry["surahs"]])  # Ibrahim (gratitude)

    def test_ledger_persisted(self):
        self.interp.process("skipped my morning routine")
        self.assertEqual(len(self.store.ledger()), 1)

    def test_hypergraph_written(self):
        self.interp.process("skipped my morning routine")
        self.assertGreater(len(self.interp.graph.edges), 0)
        self.assertGreater(len(self.interp.graph.nodes), 0)

    def test_entanglement_persisted(self):
        self.interp.process("I felt sudden grief", emotions={"grief": 0.9})
        matrix = StateMatrix.from_dict(self.store.get("entanglement"))
        self.assertGreater(matrix.priorities["ad_duha_processor"], 0)

    def test_strong_emotion_entangles(self):
        entry = self.interp.process("argued with a coworker", emotions={"anger": 0.9})
        self.assertIn("sabr_processor", entry["ripple"])

    def test_weak_emotion_does_not_entangle(self):
        entry = self.interp.process("argued with a coworker", emotions={"anger": 0.2})
        self.assertEqual(entry["ripple"], {})

    def test_verse_web_across_surahs(self):
        self.interp.process("I ate heavily at 11 PM and felt guilt", emotions={"guilt": 0.8})
        lit = self.interp.graph.lit_verses(list(self.interp.graph.nodes.keys()))
        surahs_in_web = {k.split(":")[0] for k in lit}
        self.assertGreaterEqual(len(surahs_in_web), 2)


if __name__ == "__main__":
    unittest.main()
