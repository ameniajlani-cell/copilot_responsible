from __future__ import annotations

import unittest

from ameni_recommender import (
    ApiContractError,
    VisitorProfile,
    profile_from_api_request,
    recommend,
    to_recommendation_payload,
    to_visit_plan_response,
    unavailable_response,
)
from ameni_recommender.text import canonical_depth

MINI_CATALOG = [
    {
        "exhibit_id": "EXH-001",
        "title": "Vaccins à ARN messager (démo)",
        "category": "health",
        "tags": ["health", "medicine", "innovation"],
        "year": 2020,
        "reality_status": "historical",
        "room_id": "R1",
        "visit_duration": 10,
        "depth_level": "standard",
        "description": "Fiche de démonstration.",
        "source": "Contrat d'API",
    },
    {
        "exhibit_id": "EXH-002",
        "title": "Énergie solaire accessible (démo)",
        "category": "environment",
        "tags": ["environment", "energy"],
        "year": 2018,
        "reality_status": "historical",
        "room_id": "R2",
        "visit_duration": 8,
        "depth_level": "beginner",
        "description": "Fiche de démonstration.",
        "source": "Contrat d'API",
    },
    {
        "exhibit_id": "EXH-003",
        "title": "Lanceurs spatiaux réutilisables (démo)",
        "category": "science",
        "tags": ["space", "innovation"],
        "year": 2024,
        "reality_status": "historical",
        "room_id": "R3",
        "visit_duration": 6,
        "depth_level": "detailed",
        "description": "Fiche de démonstration.",
        "source": "Contrat d'API",
    },
    {
        "exhibit_id": "EXH-004",
        "title": "Vaccin universel (projection fictive, démo)",
        "category": "health",
        "tags": ["health", "medicine"],
        "year": 2038,
        "reality_status": "fictional_future",
        "room_id": "R1",
        "visit_duration": 5,
        "depth_level": "detailed",
        "description": "Projection de démonstration.",
        "source": "Contrat d'API",
    },
]


def valid_request() -> dict:
    return {
        "interests": ["médecine", "environnement", "espace"],
        "excluded_topics": [],
        "preferred_depth": "standard",
        "time_budget_minutes": 30,
        "visited_exhibits": [],
        "text": "Je veux une visite variée.",
    }


class ApiRequestTests(unittest.TestCase):
    def test_valid_request_maps_to_temporary_profile(self) -> None:
        profile = profile_from_api_request(valid_request())
        self.assertEqual(profile.interests, ("médecine", "environnement", "espace"))
        self.assertEqual(profile.preferred_depth, "standard")
        self.assertEqual(profile.time_budget, 30)
        self.assertFalse(hasattr(profile, "text"))

    def test_depth_contract_values_are_all_supported(self) -> None:
        expected = {
            "beginner": "decouverte",
            "standard": "intermediaire",
            "detailed": "approfondi",
        }
        for api_depth, engine_depth in expected.items():
            with self.subTest(api_depth=api_depth):
                profile = profile_from_api_request(
                    {**valid_request(), "preferred_depth": api_depth}
                )
                self.assertEqual(canonical_depth(profile.preferred_depth), engine_depth)
        self.assertEqual(canonical_depth("detailed"), "approfondi")

    def test_missing_depth_defaults_to_standard(self) -> None:
        request = valid_request()
        del request["preferred_depth"]
        self.assertEqual(profile_from_api_request(request).preferred_depth, "standard")

    def test_time_budget_minutes_alias_is_supported_by_profile(self) -> None:
        for field in ("time_budget", "time_budget_minutes", "timeBudgetMinutes", "timeBudget"):
            with self.subTest(field=field):
                profile = VisitorProfile.from_mapping(
                    {"interests": ["médecine"], field: 45}
                )
                self.assertEqual(profile.time_budget, 45)

    def test_invalid_requests_produce_field_errors_for_http_422(self) -> None:
        cases = [
            ({key: value for key, value in valid_request().items() if key != "time_budget_minutes"}, "time_budget_minutes"),
            ({**valid_request(), "time_budget_minutes": 0}, "time_budget_minutes"),
            ({**valid_request(), "time_budget_minutes": 601}, "time_budget_minutes"),
            ({**valid_request(), "time_budget_minutes": 1.5}, "time_budget_minutes"),
            ({**valid_request(), "time_budget_minutes": True}, "time_budget_minutes"),
            ({**valid_request(), "interests": "médecine"}, "interests"),
            ({**valid_request(), "interests": ["x"] * 21}, "interests"),
            ({**valid_request(), "interests": ["x" * 81]}, "interests[0]"),
            ({**valid_request(), "excluded_topics": ["x"] * 21}, "excluded_topics"),
            ({**valid_request(), "preferred_depth": "expert"}, "preferred_depth"),
            ({**valid_request(), "preferred_depth": []}, "preferred_depth"),
            ({**valid_request(), "text": "x" * 501}, "text"),
            ({**valid_request(), "text": 42}, "text"),
        ]
        for request, expected_field in cases:
            with self.subTest(expected_field=expected_field):
                with self.assertRaises(ApiContractError) as caught:
                    profile_from_api_request(request)
                self.assertIn(expected_field, caught.exception.errors)

    def test_engine_enforces_interest_limits_even_without_adapter(self) -> None:
        with self.assertRaises(ValueError):
            VisitorProfile(interests=tuple("x" for _ in range(21)))
        with self.assertRaises(ValueError):
            VisitorProfile(interests=("x" * 81,))
        with self.assertRaises(ValueError):
            VisitorProfile(interests=("médecine",), time_budget=0)


class ApiCompatibilityTests(unittest.TestCase):
    def test_french_interests_match_english_contract_catalog(self) -> None:
        profile = profile_from_api_request(valid_request())
        result = recommend(profile, MINI_CATALOG, {"top_k": 3})
        self.assertEqual(result["status"], "ok")
        ids = {item["exhibit_id"] for item in result["recommendations"]}
        self.assertEqual(ids, {"EXH-001", "EXH-002", "EXH-003"})
        for item in result["recommendations"]:
            self.assertEqual(item["score"], item["relevance_score"])

    def test_exclusion_uses_the_same_concept_bridge(self) -> None:
        result = recommend(
            {"interests": ["médecine"], "excluded_topics": ["health"]},
            MINI_CATALOG,
            {"top_k": 5},
        )
        self.assertEqual(result["status"], "no_relevant_exhibits")

    def test_sante_is_also_bridged_to_health_metadata(self) -> None:
        result = recommend(
            {"interests": ["santé"], "preferred_depth": "standard"},
            MINI_CATALOG,
            {"top_k": 1},
        )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["recommendations"][0]["exhibit_id"], "EXH-001")

    def test_public_recommendation_payload_has_contract_fields_only(self) -> None:
        result = recommend(
            profile_from_api_request(valid_request()), MINI_CATALOG, {"top_k": 2}
        )
        payload = to_recommendation_payload(result)
        expected_fields = {
            "exhibit_id",
            "rank",
            "explanation",
            "title",
            "category",
            "reality_status",
            "year",
            "score",
        }
        self.assertTrue(payload)
        for item in payload:
            self.assertEqual(set(item), expected_fields)
            self.assertIsInstance(item["score"], float)

    def test_complete_public_response_uses_display_ready_arrays(self) -> None:
        profile = profile_from_api_request(valid_request())
        result = recommend(profile, MINI_CATALOG, {"top_k": 4})
        itinerary = [
            {
                "exhibit_id": "EXH-001",
                "order": 1,
                "room_id": "R1",
                "visit_duration": 10,
                "title": "Vaccins à ARN messager (démo)",
            }
        ]
        response = to_visit_plan_response(
            result,
            status="success",
            message="ignored for success",
            itinerary=itinerary,
            total_duration_minutes=10,
            time_budget_minutes=30,
            explanations=["EXH-002 écartée : elle dépasserait le temps disponible."],
        )
        self.assertEqual(
            set(response),
            {
                "status",
                "message",
                "recommendations",
                "itinerary",
                "total_duration_minutes",
                "warnings",
                "explanations",
            },
        )
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["message"], "")
        self.assertEqual(response["total_duration_minutes"], 10)
        self.assertTrue(all(isinstance(text, str) for text in response["warnings"]))
        self.assertTrue(all(isinstance(text, str) for text in response["explanations"]))
        self.assertTrue(
            any("projection fictive" in text for text in response["warnings"])
        )
        self.assertIn(
            "EXH-002 écartée : elle dépasserait le temps disponible.",
            response["explanations"],
        )

    def test_status_mapping_and_unavailable_response(self) -> None:
        no_interests = recommend({"interests": []}, MINI_CATALOG)
        response = to_visit_plan_response(no_interests)
        self.assertEqual(response["status"], "needs_clarification")
        self.assertTrue(response["message"])

        no_relevant = recommend({"interests": ["xyzzynconnu"]}, MINI_CATALOG)
        self.assertEqual(
            to_visit_plan_response(no_relevant)["status"], "partial"
        )

        empty_catalog = recommend({"interests": ["médecine"]}, [])
        self.assertEqual(
            to_visit_plan_response(empty_catalog)["status"], "unavailable"
        )

        unavailable = unavailable_response("Catalogue hors contrat.")
        self.assertEqual(unavailable["status"], "unavailable")
        self.assertEqual(unavailable["message"], "Catalogue hors contrat.")
        self.assertEqual(unavailable["recommendations"], [])
        self.assertEqual(unavailable["itinerary"], [])

        refused = to_visit_plan_response(
            no_relevant,
            status="refused",
            message="Demande refusée.",
            explanations=["ne doit pas être affiché"],
        )
        self.assertEqual(refused["recommendations"], [])
        self.assertEqual(refused["itinerary"], [])
        self.assertEqual(refused["warnings"], [])
        self.assertEqual(refused["explanations"], [])

    def test_duration_contract_is_enforced(self) -> None:
        result = recommend(
            profile_from_api_request(valid_request()), MINI_CATALOG, {"top_k": 1}
        )
        itinerary = [
            {
                "exhibit_id": "EXH-001",
                "order": 1,
                "room_id": "R1",
                "visit_duration": 10,
                "title": "Vaccins à ARN messager (démo)",
            }
        ]
        with self.assertRaises(ValueError):
            to_visit_plan_response(result, itinerary=itinerary)
        with self.assertRaises(ValueError):
            to_visit_plan_response(
                result,
                itinerary=itinerary,
                total_duration_minutes=31,
                time_budget_minutes=30,
            )
        with self.assertRaises(ValueError):
            to_visit_plan_response(
                result,
                total_duration_minutes=-1,
            )
        with self.assertRaises(ValueError):
            to_visit_plan_response(
                result,
                status="success",
                time_budget_minutes=30,
            )


if __name__ == "__main__":
    unittest.main()
