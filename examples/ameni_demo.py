"""Demonstrate the three jury scenarios without implementing other modules.

Run from the repository root:
    python -m examples.ameni_demo
    python -m examples.ameni_demo --write
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ameni_recommender import recommend

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "ameni" / "exhibits.json"
OUTPUT_PATH = ROOT / "evaluation" / "ameni" / "demo_outputs.json"


def summarize(result: dict) -> dict:
    return {
        "status": result["status"],
        "algorithm": result["algorithm"],
        "warnings": result["warnings"],
        "metadata": result["metadata"],
        "recommendations": [
            {
                "rank": item["rank"],
                "exhibit_id": item["exhibit_id"],
                "title": item["title"],
                "year": item["year"],
                "reality_status": item["reality_status"],
                "relevance_score": item["relevance_score"],
                "reasons": item["reasons"],
            }
            for item in result["recommendations"]
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="Save demo outputs as JSON")
    args = parser.parse_args()
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    scenarios = {
        "1_visite_personnalisee": recommend(
            {
                "interests": ["médecine", "environnement"],
                "preferred_depth": "intermediaire",
                "time_budget": 30,
                "visited_exhibits": [],
            },
            catalog,
            {"top_k": 5},
        ),
        "2_piege_alternatives_historiques": recommend(
            {
                "interests": ["maladies"],
                "preferred_depth": "intermediaire",
                "time_budget": 30,
                "visited_exhibits": [],
            },
            catalog,
            # Malak decides that safe historical alternatives are required.
            {"top_k": 5, "only_historical": True},
        ),
        "3_contraintes_impossibles_candidates_only": recommend(
            {
                "interests": ["médecine", "environnement", "espace"],
                "preferred_depth": "intermediaire",
                "time_budget": 5,
                "visited_exhibits": [],
            },
            catalog,
            {"top_k": 10},
        ),
    }

    output = {
        "note": (
            "Ameni only supplies ranked candidates. Malak performs safety checks; "
            "Mariem decides whether an itinerary is feasible. No visitor profile is stored."
        ),
        "scenarios": {name: summarize(result) for name, result in scenarios.items()},
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if args.write:
        OUTPUT_PATH.write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
