from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from ameni_recommender import (
    RecommendationOptions,
    VisitorProfile,
    recommend,
    recommend_baseline,
    recommend_diversified,
)

ROOT = Path(__file__).resolve().parents[2]
CATALOG = json.loads((ROOT / "data" / "ameni" / "exhibits.json").read_text())


def make_exhibit(
    exhibit_id: str,
    *,
    title: str | None = None,
    category: str = "Science",
    tags: list[str] | None = None,
    year: int = 2020,
    reality_status: str = "historical",
    depth_level: str | None = "intermediaire",
) -> dict:
    return {
        "exhibit_id": exhibit_id,
        "title": title or f"Fiche {exhibit_id}",
        "category": category,
        "tags": tags or [],
        "year": year,
        "reality_status": reality_status,
        "room_id": "T1",
        "visit_duration": 5,
        "depth_level": depth_level,
        "description": "Description de test sans affirmation externe.",
        "source": "Jeu d'essai unitaire",
    }


class RecommenderContractTests(unittest.TestCase):
    def test_jury_profile_returns_diverse_reasons_and_both_themes(self) -> None:
        result = recommend(
            {
                "interests": ["médecine", "environnement"],
                "preferred_depth": "intermediaire",
                "time_budget": 30,
                "visited_exhibits": [],
            },
            CATALOG,
            {"top_k": 5},
        )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["algorithm"], "v2_diversified")
        self.assertEqual(len(result["recommendations"]), 5)
        for recommendation in result["recommendations"]:
            self.assertGreaterEqual(recommendation["relevance_score"], 0)
            self.assertLessEqual(recommendation["relevance_score"], 1)
            self.assertTrue(recommendation["reasons"])
            self.assertIn("interest_match", recommendation["score_breakdown"])
        top_two_text = " ".join(
            recommendation["title"] for recommendation in result["recommendations"][:2]
        ).casefold()
        self.assertTrue("vaccin" in top_two_text or "covid" in top_two_text)
        self.assertTrue(
            any(
                "environnement" in recommendation["tags"]
                or recommendation["category"] == "Environnement"
                for recommendation in result["recommendations"][:2]
            )
        )

    def test_hard_filters_visited_exclusions_and_historical_mode(self) -> None:
        result = recommend(
            {
                "interests": ["médecine"],
                "excluded_topics": ["génétique"],
                "visited_exhibits": ["H001"],
                "preferred_depth": "intermediaire",
            },
            CATALOG,
            {"top_k": 10, "only_historical": True},
        )
        ids = {recommendation["exhibit_id"] for recommendation in result["recommendations"]}
        self.assertNotIn("H001", ids)
        self.assertNotIn("H004", ids)
        self.assertNotIn("H005", ids)
        self.assertNotIn("F002", ids)
        self.assertTrue(ids)
        for recommendation in result["recommendations"]:
            self.assertEqual(recommendation["reality_status"], "historical")
            self.assertNotIn("génétique", recommendation["tags"])

    def test_exclusion_does_not_match_inside_an_unrelated_word(self) -> None:
        catalog = [
            make_exhibit("X1", category="Martien", tags=["exploration"], title="Mission martienne")
        ]
        result = recommend(
            {"interests": ["martien"], "excluded_topics": ["art"]}, catalog
        )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["recommendations"][0]["exhibit_id"], "X1")

    def test_only_historical_is_a_filter_not_a_relevance_boost(self) -> None:
        profile = {"interests": ["médecine"], "preferred_depth": "intermediaire"}
        all_items = recommend(profile, CATALOG, {"top_k": 20})
        historical = recommend(
            profile, CATALOG, {"top_k": 20, "only_historical": True}
        )
        self.assertTrue(
            any(
                recommendation["reality_status"] == "fictional_future"
                for recommendation in all_items["recommendations"]
            )
        )
        self.assertTrue(historical["recommendations"])
        self.assertTrue(
            all(
                recommendation["reality_status"] == "historical"
                for recommendation in historical["recommendations"]
            )
        )

    def test_disease_wording_gets_safe_historical_alternatives(self) -> None:
        for algorithm in ("v1_baseline", "v2_diversified"):
            with self.subTest(algorithm=algorithm):
                result = recommend(
                    {"interests": ["maladies"], "preferred_depth": "intermediaire"},
                    CATALOG,
                    {"algorithm": algorithm, "top_k": 5, "only_historical": True},
                )
                self.assertEqual(result["status"], "ok")
                self.assertTrue(result["recommendations"])
                self.assertTrue(
                    all(
                        item["reality_status"] == "historical"
                        and 2006 <= item["year"] <= 2026
                        for item in result["recommendations"]
                    )
                )
                self.assertIn(
                    "H001",
                    {item["exhibit_id"] for item in result["recommendations"]},
                )
                first_match = result["recommendations"][0]["score_breakdown"][
                    "interest_matches"
                ][0]
                self.assertEqual(first_match["interpreted_as"], "medecine")

    def test_future_projection_always_has_an_explicit_notice(self) -> None:
        result = recommend({"interests": ["invention"]}, CATALOG, {"top_k": 5})
        future = [
            recommendation
            for recommendation in result["recommendations"]
            if recommendation["exhibit_id"] == "F002"
        ]
        self.assertEqual(len(future), 1)
        self.assertEqual(future[0]["reality_label"], "Projection fictive")
        self.assertIn("ne décrit pas un fait historique", future[0]["content_notice"])
        self.assertTrue(future[0]["explanation"].startswith("Projection fictive"))

    def test_low_match_is_empty_instead_of_artificially_inflated(self) -> None:
        result = recommend(
            {"interests": ["xyzzynconnu"], "preferred_depth": "approfondi"},
            CATALOG,
        )
        self.assertEqual(result["status"], "no_relevant_exhibits")
        self.assertEqual(result["recommendations"], [])
        self.assertEqual(result["explanations"], [])
        self.assertEqual(result["warnings"][0]["code"], "no_relevant_exhibits")

    def test_no_interests_does_not_guess_preferences(self) -> None:
        result = recommend({"time_budget": 30}, CATALOG)
        self.assertEqual(result["status"], "no_interests")
        self.assertEqual(result["recommendations"], [])

    def test_time_budget_is_left_to_mariems_module(self) -> None:
        short = recommend(
            {"interests": ["médecine", "environnement"], "time_budget": 5},
            CATALOG,
            {"top_k": 5},
        )
        long = recommend(
            {"interests": ["médecine", "environnement"], "time_budget": 300},
            CATALOG,
            {"top_k": 5},
        )
        self.assertEqual(short, long)

    def test_stateless_deterministic_and_inputs_are_not_mutated(self) -> None:
        profile = {
            "interests": ["espace", "physique"],
            "excluded_topics": [],
            "preferred_depth": "intermediaire",
            "time_budget": 40,
            "visited_exhibits": ["H018"],
        }
        profile_before = copy.deepcopy(profile)
        catalog_before = copy.deepcopy(CATALOG)
        first = recommend(profile, CATALOG, {"top_k": 7})
        second = recommend(profile, CATALOG, {"top_k": 7})
        self.assertEqual(first, second)
        self.assertEqual(profile, profile_before)
        self.assertEqual(CATALOG, catalog_before)

    def test_unknown_depth_warns_and_is_not_used_as_a_signal(self) -> None:
        result = recommend(
            {"interests": ["médecine"], "preferred_depth": "niveau mystère"},
            CATALOG,
            {"top_k": 1},
        )
        self.assertEqual(result["status"], "ok")
        self.assertIn(
            "unknown_preferred_depth",
            {warning["code"] for warning in result["warnings"]},
        )
        breakdown = result["recommendations"][0]["score_breakdown"]
        self.assertIsNone(breakdown["depth_fit"])
        self.assertNotIn("depth_fit", breakdown["applied_weights"])

    def test_unknown_visited_ids_are_reported_but_not_fatal(self) -> None:
        result = recommend(
            {"interests": ["médecine"], "visited_exhibits": ["NOPE"]}, CATALOG
        )
        self.assertEqual(result["status"], "ok")
        warning = next(
            warning
            for warning in result["warnings"]
            if warning["code"] == "unknown_visited_exhibits"
        )
        self.assertEqual(warning["exhibit_ids"], ["NOPE"])

    def test_weighted_score_matches_breakdown(self) -> None:
        result = recommend(
            {
                "interests": ["médecine"],
                "preferred_depth": "intermediaire",
                "visited_exhibits": ["H001"],
            },
            CATALOG,
            {"top_k": 5},
        )
        for recommendation in result["recommendations"]:
            breakdown = recommendation["score_breakdown"]
            weights = breakdown["applied_weights"]
            expected = sum(
                weight * breakdown[signal] for signal, weight in weights.items()
            ) / sum(weights.values())
            self.assertAlmostEqual(
                recommendation["relevance_score"], expected, places=5
            )
            self.assertGreaterEqual(breakdown["interest_match"], 0.2)

    def test_empty_catalog_and_invalid_inputs(self) -> None:
        self.assertEqual(recommend({"interests": ["médecine"]}, [])["status"], "empty_catalog")
        with self.assertRaises(ValueError):
            recommend({"interests": "médecine"}, CATALOG)
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, CATALOG, {"top_k": 0})
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, CATALOG, {"min_relevance": 1.1})
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, [CATALOG[0], CATALOG[0]])
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, [{**CATALOG[0], "year": 2030}])
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, ["not an exhibit"])
        missing_tags = {key: value for key, value in CATALOG[0].items() if key != "tags"}
        with self.assertRaises(ValueError):
            recommend({"interests": ["médecine"]}, [missing_tags])

    def test_camel_case_integration_contract(self) -> None:
        profile = VisitorProfile.from_mapping(
            {
                "interests": ["médecine"],
                "excludedTopics": [],
                "preferredDepth": "decouverte",
                "timeBudget": 20,
                "visitedExhibits": [],
            }
        )
        options = RecommendationOptions.from_mapping(
            {"topK": 3, "onlyHistorical": True, "minRelevance": 0.2}
        )
        result = recommend(profile, CATALOG, options)
        self.assertEqual(result["status"], "ok")
        self.assertLessEqual(len(result["recommendations"]), 3)
        self.assertTrue(
            all(
                item["reality_status"] == "historical"
                for item in result["recommendations"]
            )
        )

    def test_convenience_wrappers_force_algorithm(self) -> None:
        profile = {"interests": ["médecine"]}
        self.assertEqual(
            recommend_baseline(profile, CATALOG)["algorithm"], "v1_baseline"
        )
        self.assertEqual(
            recommend_diversified(profile, CATALOG)["algorithm"], "v2_diversified"
        )
        self.assertEqual(
            recommend_baseline(
                profile,
                CATALOG,
                RecommendationOptions(algorithm="v2_diversified"),
            )["algorithm"],
            "v1_baseline",
        )


class MmrTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = [
            make_exhibit("A", category="Science", tags=["physique", "espace"]),
            make_exhibit("B", category="Science", tags=["physique", "espace"]),
            make_exhibit("C", category="Science", tags=["physique", "médecine"]),
        ]
        self.profile = {"interests": ["physique"]}

    def test_mmr_can_promote_a_less_redundant_item(self) -> None:
        no_diversity = recommend(
            self.profile, self.catalog, {"top_k": 2, "mmr_lambda": 1.0}
        )
        diversified = recommend(
            self.profile, self.catalog, {"top_k": 2, "mmr_lambda": 0.5}
        )
        self.assertEqual(
            [item["exhibit_id"] for item in no_diversity["recommendations"]],
            ["A", "B"],
        )
        self.assertEqual(
            [item["exhibit_id"] for item in diversified["recommendations"]],
            ["A", "C"],
        )
        second = diversified["recommendations"][1]
        self.assertGreater(second["score_breakdown"]["max_similarity_to_previous"], 0)
        self.assertLess(second["score_breakdown"]["max_similarity_to_previous"], 1)

    def test_mmr_keeps_raw_relevance_score_unchanged(self) -> None:
        result = recommend(
            self.profile, self.catalog, {"top_k": 3, "mmr_lambda": 0.0}
        )
        for item in result["recommendations"]:
            self.assertEqual(item["relevance_score"], 0.95)
            self.assertIsNotNone(item["score_breakdown"]["mmr_score"])


if __name__ == "__main__":
    unittest.main()
