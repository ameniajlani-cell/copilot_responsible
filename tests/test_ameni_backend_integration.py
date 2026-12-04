# -*- coding: utf-8 -*-
"""Integration checks between Malak's backend and Ameni's real engine."""

import os
import unittest

os.environ["USE_OLLAMA"] = "0"

from backend import adapters
from backend.catalogue import load_catalogue


class AmeniBackendIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalogue()
        self.profile = {
            "interests": ["médecine", "environnement"],
            "excluded_topics": [],
            "preferred_depth": "standard",
            "time_budget_minutes": 30,
            "visited_exhibits": [],
        }

    def test_real_engine_returns_backend_contract(self):
        result = adapters.recommend(self.profile)
        self.assertIsInstance(result, list)
        self.assertTrue(result)
        for item in result:
            self.assertEqual(
                set(item), {"exhibit_id", "rank", "score", "reason"}
            )
            self.assertIn(item["exhibit_id"], self.catalog)
            self.assertIsInstance(item["rank"], int)
            self.assertIsInstance(item["score"], float)
            self.assertTrue(0.0 <= item["score"] <= 1.0)
            self.assertIsInstance(item["reason"], str)
            self.assertTrue(item["reason"])

    def test_real_engine_is_used_not_the_old_mock(self):
        result = adapters.recommend(self.profile)
        self.assertTrue(
            any(
                "Réalisation historique" in item["reason"]
                or "Projection fictive" in item["reason"]
                for item in result
            )
        )

    def test_backend_ids_are_preserved(self):
        result = adapters.recommend(
            {**self.profile, "interests": ["médecine"]}
        )
        ids = {item["exhibit_id"] for item in result}
        self.assertTrue(ids)
        self.assertTrue(ids.issubset(self.catalog))


if __name__ == "__main__":
    unittest.main()
