"""Consistency checks between executed evaluation artifacts and documentation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = json.loads(
    (ROOT / "evaluation" / "ameni" / "results.json").read_text(encoding="utf-8")
)
README = (ROOT / "README.md").read_text(encoding="utf-8")
DEMO = json.loads(
    (ROOT / "evaluation" / "ameni" / "demo_outputs.json").read_text(encoding="utf-8")
)


class EvaluationArtifactTests(unittest.TestCase):
    def test_evaluation_scope_and_contract_validity(self) -> None:
        self.assertEqual(RESULTS["catalog_size"], 41)
        self.assertEqual(RESULTS["scenario_count"], 30)
        self.assertEqual(RESULTS["ranking_scenario_count"], 25)
        self.assertEqual(RESULTS["behavior_scenario_count"], 5)
        self.assertEqual(len(RESULTS["per_scenario"]), 30)
        for algorithm in ("v1_baseline", "v2_diversified"):
            self.assertEqual(RESULTS["contract_violations"][algorithm], [])
            self.assertEqual(
                RESULTS["aggregate"][algorithm]["status_checks_passed"], 30
            )

    def test_documented_metrics_match_the_executed_results(self) -> None:
        for algorithm in ("v1_baseline", "v2_diversified"):
            aggregate = RESULTS["aggregate"][algorithm]
            for metric in (
                "precision_at_k",
                "recall_at_k",
                "ndcg_at_k",
                "intra_list_diversity",
                "catalog_coverage",
            ):
                rendered = f"{aggregate[metric]:.4f}"
                self.assertIn(rendered, README)

    def test_demo_trap_alternatives_are_all_historical(self) -> None:
        trap = DEMO["scenarios"]["2_piege_alternatives_historiques"]
        self.assertEqual(trap["status"], "ok")
        self.assertTrue(trap["recommendations"])
        self.assertTrue(
            all(
                item["reality_status"] == "historical"
                for item in trap["recommendations"]
            )
        )
        self.assertTrue(
            all(2006 <= item["year"] <= 2026 for item in trap["recommendations"])
        )


if __name__ == "__main__":
    unittest.main()
