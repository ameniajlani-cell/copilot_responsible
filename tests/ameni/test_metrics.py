from __future__ import annotations

import math
import unittest

from ameni_recommender.metrics import (
    catalog_coverage,
    intra_list_diversity,
    mean,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


class MetricTests(unittest.TestCase):
    def test_precision_and_recall_use_documented_denominators(self) -> None:
        recommended = ["a", "b", "c"]
        relevant = {"a", "c"}
        self.assertAlmostEqual(precision_at_k(recommended, relevant, 3), 2 / 3)
        self.assertAlmostEqual(precision_at_k(recommended, relevant, 5), 2 / 5)
        self.assertAlmostEqual(recall_at_k(recommended, relevant, 3), 1.0)
        self.assertIsNone(recall_at_k(recommended, set(), 3))

    def test_ndcg_rewards_relevant_items_at_the_top(self) -> None:
        judgments = {"a": 3, "b": 3, "c": 3}
        self.assertAlmostEqual(ndcg_at_k(["a", "b"], judgments, 2), 1.0)
        lower = ndcg_at_k(["a", "x"], judgments, 2)
        self.assertIsNotNone(lower)
        self.assertLess(lower, 1.0)
        binary = {"a": 1, "b": 1}
        expected = 1 / (1 + 1 / math.log2(3))
        self.assertAlmostEqual(ndcg_at_k(["a", "x"], binary, 2), expected)
        self.assertIsNone(ndcg_at_k(["a"], {}, 2))

    def test_intra_list_diversity(self) -> None:
        identical = [{"tags": ["a", "b"]}, {"tags": ["a", "b"]}]
        disjoint = [{"tags": ["a"]}, {"tags": ["b"]}]
        self.assertEqual(intra_list_diversity(identical), 0.0)
        self.assertEqual(intra_list_diversity(disjoint), 1.0)
        self.assertEqual(intra_list_diversity([{"tags": ["a"]}]), 0.0)

    def test_catalog_coverage_and_mean(self) -> None:
        self.assertEqual(catalog_coverage([["a", "b"], ["b", "c"]], 4), 3 / 4)
        self.assertEqual(mean([]), 0.0)
        self.assertEqual(mean([0.5, 1.0]), 0.75)

    def test_invalid_k_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            precision_at_k([], set(), 0)
        with self.assertRaises(ValueError):
            recall_at_k([], set(), -1)
        with self.assertRaises(ValueError):
            ndcg_at_k([], {}, 0)


if __name__ == "__main__":
    unittest.main()
