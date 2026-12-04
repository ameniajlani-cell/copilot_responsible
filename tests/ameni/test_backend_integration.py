from __future__ import annotations

import unittest

from ameni_recommender import recommend_for_backend

BACKEND_CATALOG = [
    {
        "exhibit_id": "EXH-001",
        "title": "Vaccins à ARN messager (démo)",
        "category": "health",
        "tags": ["medecine", "innovation"],
        "year": 2020,
        "reality_status": "historical",
        "room_id": "R1",
        "visit_duration": 10,
        "description": "Fiche de démonstration.",
        "source": "Catalogue backend",
    },
    {
        "exhibit_id": "EXH-002",
        "title": "Énergie solaire accessible (démo)",
        "category": "environment",
        "tags": ["environnement", "energie"],
        "year": 2018,
        "reality_status": "historical",
        "room_id": "R2",
        "visit_duration": 8,
        "description": "Fiche de démonstration.",
        "source": "Catalogue backend",
    },
    {
        "exhibit_id": "EXH-004",
        "title": "Vaccin universel (projection fictive, démo)",
        "category": "health",
        "tags": ["medecine", "futur"],
        "year": 2038,
        "reality_status": "fictional_future",
        "room_id": "R3",
        "visit_duration": 10,
        "description": "Projection fictive de démonstration.",
        "source": "Catalogue backend",
    },
]


class BackendAdapterTests(unittest.TestCase):
    def test_shape_matches_backend_adapter_contract(self) -> None:
        result = recommend_for_backend(
            {"interests": ["médecine"], "time_budget_minutes": 30},
            BACKEND_CATALOG,
        )
        self.assertTrue(result)
        for item in result:
            self.assertEqual(
                set(item), {"exhibit_id", "rank", "score", "reason"}
            )
            self.assertIsInstance(item["exhibit_id"], str)
            self.assertIsInstance(item["rank"], int)
            self.assertIsInstance(item["score"], float)
            self.assertTrue(0.0 <= item["score"] <= 1.0)
            self.assertIsInstance(item["reason"], str)
            self.assertTrue(item["reason"])
        self.assertEqual(
            [item["rank"] for item in result],
            list(range(1, len(result) + 1)),
        )

    def test_uses_backend_catalog_ids_and_french_english_bridge(self) -> None:
        result = recommend_for_backend(
            {"interests": ["médecine", "environnement"], "time_budget_minutes": 30},
            BACKEND_CATALOG,
        )
        ids = {item["exhibit_id"] for item in result}
        self.assertEqual(ids, {"EXH-001", "EXH-002", "EXH-004"})

    def test_filters_visited_and_exclusions(self) -> None:
        result = recommend_for_backend(
            {
                "interests": ["médecine", "environnement"],
                "excluded_topics": ["health"],
                "visited_exhibits": ["EXH-002"],
                "time_budget_minutes": 30,
            },
            BACKEND_CATALOG,
        )
        self.assertEqual(result, [])

    def test_no_match_returns_empty_list_not_a_fake_success(self) -> None:
        result = recommend_for_backend(
            {"interests": ["xyzzynconnu"], "time_budget_minutes": 30},
            BACKEND_CATALOG,
        )
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
