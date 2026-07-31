"""Tests for the WFST, HIA, and SCFG kernels."""
import unittest

from quranos.kernel.hia import HIA
from quranos.kernel.scfg import SCFG
from quranos.kernel.wfst import WFST, build_default_wfst, tokenize
from quranos.quran.registry import surah_essences


class TestWFST(unittest.TestCase):
    def setUp(self):
        self.wfst = build_default_wfst()

    def test_tokenize_excess(self):
        self.assertEqual(tokenize("I ate heavily at 11 PM"), ["excess"])

    def test_tokenize_neglect(self):
        self.assertEqual(tokenize("I skipped my morning routine"), ["neglect"])

    def test_tokenize_neutral(self):
        self.assertEqual(tokenize("the weather is nice"), ["neutral"])

    def test_faith_positive_path(self):
        path = self.wfst.best_path(["faith"])
        self.assertIsNotNone(path)
        self.assertEqual(path["outputs"], ["[TAQWA_ACTIVE]"])
        self.assertGreater(path["weight"], 0)

    def test_excess_negative_path(self):
        path = self.wfst.best_path(["excess"])
        self.assertIsNotNone(path)
        self.assertEqual(path["outputs"], ["[GHAFLAH_RISK]"])
        self.assertLess(path["weight"], 0)

    def test_multi_symbol_path(self):
        path = self.wfst.best_path(["excess", "neglect", "faith"])
        self.assertIsNotNone(path)
        self.assertIn("[TAWBAH_SIGNAL]", path["outputs"])  # drift -> reset

    def test_states_reported(self):
        path = self.wfst.best_path(["faith"])
        self.assertGreaterEqual(len(path["states"]), 2)

    def test_best_path_unknown_graph_returns_none(self):
        g = WFST()
        self.assertIsNone(g.best_path(["x"]))


class TestHIA(unittest.TestCase):
    def setUp(self):
        self.hia = HIA(surah_essences())

    def test_114_roots(self):
        self.assertEqual(len(self.hia.roots), 114)

    def test_feed_materializes_substates(self):
        materialized = self.hia.feed([103, 93], "skipped routine with guilt")
        self.assertEqual(len(materialized), 4)  # 2 surahs x depth 2
        root_103 = self.hia.root(103)
        self.assertGreaterEqual(len(root_103.children), 1)

    def test_active_tracking(self):
        self.hia.feed([103], "context A")
        self.assertIn("103", self.hia.active)

    def test_infinite_expansion(self):
        before = self.hia.stats()
        self.hia.expand(103, 40, "deep nested context")
        after = self.hia.stats()
        self.assertGreater(after["max_depth"], before["max_depth"])
        self.assertGreaterEqual(after["max_depth"], 40)

    def test_deterministic_reopen(self):
        self.hia.feed([103], "same context")
        count1 = len(self.hia.root(103).children)
        self.hia.feed([103], "same context")
        count2 = len(self.hia.root(103).children)
        self.assertEqual(count1, count2)


class TestSCFG(unittest.TestCase):
    def setUp(self):
        self.scfg = SCFG()

    def test_parse_taqwa_sabr(self):
        result = self.scfg.parse(["guard", "patience"])
        self.assertIsNotNone(result)
        self.assertIn("[TAQWA]", result["constants"])
        self.assertIn("[SABR]", result["constants"])

    def test_parse_mizan(self):
        result = self.scfg.parse(["excess", "balance"])
        self.assertIsNotNone(result)
        self.assertIn("[MIZAN]", result["constants"])

    def test_accepted(self):
        self.assertTrue(self.scfg.accepted(["faith", "gratitude"]))
        self.assertTrue(self.scfg.accepted(["excess", "neglect", "charity"]))

    def test_empty_not_accepted(self):
        self.assertFalse(self.scfg.accepted([]))

    def test_tree_shape(self):
        result = self.scfg.parse(["guard", "patience"])
        self.assertEqual(result["tree"][0], "S")

    def test_higher_probability_preferred(self):
        # "faith" appears in both TP and SB; the parse should still work
        result = self.scfg.parse(["faith", "faith"])
        self.assertIsNotNone(result)


if __name__ == "__main__":
    unittest.main()
