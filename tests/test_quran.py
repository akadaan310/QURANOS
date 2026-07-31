"""Tests for the Quran registry, navigation vectors, and exploration."""
import tempfile
import unittest

from quranos.quran import registry
from quranos.quran.explore import ExploreEngine
from quranos.quran.vectors import (
    DEFAULT_VECTORS,
    VectorRegistry,
    default_vector,
    evaluate_new_vector,
)
from quranos.storage.store import Store

from .fakes import FakeRouter


class TestRegistry(unittest.TestCase):
    def test_114_surahs(self):
        self.assertEqual(len(registry.surahs()), 114)

    def test_surah_lookup(self):
        self.assertEqual(registry.surah(1)["name_en"], "Al-Fatiha")
        self.assertIsNone(registry.surah(999))

    def test_essences_complete(self):
        essences = registry.surah_essences()
        self.assertEqual(len(essences), 114)
        for sid, (name, essence) in essences.items():
            self.assertTrue(name)
            self.assertTrue(essence)

    def test_curated_ayah(self):
        self.assertIn("clock is running", registry.ayah_text(103, 1))

    def test_fallback_ayah(self):
        text = registry.ayah_text(103, 999)
        self.assertIn("reference: Surah 103, ayah 999", text)

    def test_first_curated_ayah(self):
        self.assertEqual(registry.first_curated_ayah(7), 31)
        self.assertIsNone(registry.first_curated_ayah(6))


class TestVectors(unittest.TestCase):
    def test_exactly_30_defaults(self):
        self.assertEqual(len(DEFAULT_VECTORS), 30)

    def test_unique_ids(self):
        ids = [v["id"] for v in DEFAULT_VECTORS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_required_keys(self):
        for v in DEFAULT_VECTORS:
            for key in ("id", "name", "formula", "template"):
                self.assertIn(key, v)
                self.assertTrue(v[key])

    def test_spec_specific_vectors_present(self):
        for expected in ("AL-PORTAL", "AL-MIZAN", "AT-TAQWA", "AL-GHAFLAH", "AR-RAHMAN",
                         "AL-MUTAFFIFIN", "AL-HUMAZAH", "AL-IKHLAS", "AL-FALAQ", "AN-NAS"):
            self.assertIsNotNone(default_vector(expected), expected)

    def test_default_vector_unknown(self):
        self.assertIsNone(default_vector("NOPE"))

    def test_registry_custom_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            reg = VectorRegistry(store)
            self.assertEqual(reg.count(), 30)
            reg.add_custom({"id": "CUSTOM-1", "name": "x", "formula": "f", "template": "t"})
            self.assertEqual(reg.count(), 31)
            self.assertIsNotNone(reg.get("CUSTOM-1"))
            reloaded = VectorRegistry(Store(tmp))
            self.assertEqual(reloaded.count(), 31)


class TestExplore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_explore_through_vector(self):
        engine = ExploreEngine(self.store, FakeRouter())
        result = engine.explore(103, 1, "AL-ASR")
        self.assertEqual(result["vector"]["id"], "AL-ASR")
        self.assertEqual(result["analysis"], "analysis-response")
        self.assertIn("Al-Asr", result["header"])
        self.assertIn("Surah 103", result["header"])
        self.assertIsNone(result["new_vector"])

    def test_explore_unknown_vector(self):
        engine = ExploreEngine(self.store, FakeRouter())
        with self.assertRaises(ValueError):
            engine.explore(103, 1, "NOPE")

    def test_evaluate_new_vector_returns_none_when_no_paradigm(self):
        reg = VectorRegistry(self.store)
        new = evaluate_new_vector(reg, FakeRouter(), self.store)
        self.assertIsNone(new)
        self.assertEqual(reg.count(), 30)

    def test_evaluate_new_vector_proposes_vector(self):
        proposed = (
            '{"new_vector": {"id": "CROSSOVER-1", "name": "The Crossover Vector", '
            '"formula": "f", "template": "t"}}'
        )
        router = FakeRouter(responses=[proposed])
        reg = VectorRegistry(self.store)
        new = evaluate_new_vector(reg, router, self.store)
        self.assertIsNotNone(new)
        self.assertEqual(new["id"], "CROSSOVER-1")
        self.assertEqual(reg.count(), 31)

    def test_evaluate_new_vector_no_endpoint(self):
        reg = VectorRegistry(self.store)
        new = evaluate_new_vector(reg, FakeRouter(endpoint=False), self.store)
        self.assertIsNone(new)


if __name__ == "__main__":
    unittest.main()
