"""Run Ameni's baseline and improved ranker on the annotated scenarios.

Usage (from repository root):
    python -m evaluation.ameni.run_evaluation

The script writes results.json and RESULTS.md next to this file. It exits with
a non-zero status if a hard filter, output contract, or expected status fails.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ameni_recommender.engine import recommend
from ameni_recommender.metrics import (
    catalog_coverage,
    intra_list_diversity,
    mean,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from ameni_recommender.models import Exhibit
from ameni_recommender.text import contains_token_phrase, tokenize

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "ameni"
OUTPUT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = DATA_DIR / "exhibits.json"
SCENARIOS_PATH = DATA_DIR / "evaluation_profiles.json"
ALGORITHMS = ("v1_baseline", "v2_diversified")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 6)


def _excluded_in_output(recommendation: dict[str, Any], topic: str) -> bool:
    """Independent output-side check of the strict exclusion contract."""

    topic_tokens = tokenize(topic)
    if not topic_tokens:
        return False
    fields = [
        recommendation["category"],
        *recommendation["tags"],
        recommendation["title"],
        recommendation["description"],
    ]
    for field in fields:
        field_tokens = tokenize(field)
        if contains_token_phrase(field_tokens, topic_tokens):
            return True
        if len(topic_tokens) > 1 and set(topic_tokens).issubset(field_tokens):
            return True
    return False


def _check_output_contract(
    result: dict[str, Any],
    scenario: dict[str, Any],
    algorithm: str,
) -> list[str]:
    violations: list[str] = []
    recommendations = result.get("recommendations")
    if not isinstance(recommendations, list):
        return ["recommendations is not a list"]

    ids = [recommendation.get("exhibit_id") for recommendation in recommendations]
    if len(ids) != len(set(ids)):
        violations.append("duplicate exhibit_id in recommendations")

    profile = scenario["profile"]
    visited = set(profile.get("visited_exhibits", []))
    for expected_rank, recommendation in enumerate(recommendations, start=1):
        exhibit_id = recommendation.get("exhibit_id")
        prefix = f"{algorithm}/{scenario['id']}/{exhibit_id}"
        if recommendation.get("rank") != expected_rank:
            violations.append(f"{prefix}: non-sequential rank")
        if exhibit_id in visited:
            violations.append(f"{prefix}: visited exhibit was recommended")
        for topic in profile.get("excluded_topics", []):
            if _excluded_in_output(recommendation, topic):
                violations.append(f"{prefix}: excluded topic {topic!r} is present")
        if scenario["options"].get("only_historical") and recommendation.get(
            "reality_status"
        ) != "historical":
            violations.append(f"{prefix}: non-historical item in strict mode")
        score = recommendation.get("relevance_score")
        if not isinstance(score, (int, float)) or not 0 <= score <= 1:
            violations.append(f"{prefix}: relevance_score outside [0, 1]")
        reasons = recommendation.get("reasons")
        if not isinstance(reasons, list) or not reasons:
            violations.append(f"{prefix}: missing grounded reasons")
        expected_explanation = " ".join(
            (recommendation.get("content_notice", ""), *(reasons or []))
        )
        if recommendation.get("explanation") != expected_explanation:
            violations.append(f"{prefix}: explanation is not grounded in status and reasons")
        if recommendation.get("reality_status") == "fictional_future":
            if recommendation.get("reality_label") != "Projection fictive":
                violations.append(f"{prefix}: future item lacks fictional label")
            if "ne décrit pas un fait historique" not in recommendation.get(
                "content_notice", ""
            ):
                violations.append(f"{prefix}: future item lacks factual-status notice")
    return violations


def _validate_annotations(
    scenarios: list[dict[str, Any]], catalog_by_id: dict[str, Exhibit]
) -> list[str]:
    errors: list[str] = []
    for scenario in scenarios:
        profile = scenario["profile"]
        visited = set(profile.get("visited_exhibits", []))
        for exhibit_id, grade in scenario["judgments"].items():
            prefix = f"{scenario['id']}/{exhibit_id}"
            if exhibit_id not in catalog_by_id:
                errors.append(f"{prefix}: judged exhibit is absent from catalog")
                continue
            if not isinstance(grade, int) or not 0 <= grade <= 3:
                errors.append(f"{prefix}: judgment must be in 0..3")
            if exhibit_id in visited:
                errors.append(f"{prefix}: judged exhibit is marked as visited")
            exhibit = catalog_by_id[exhibit_id]
            if scenario["options"].get("only_historical") and exhibit.reality_status != "historical":
                errors.append(f"{prefix}: future judgment in a historical-only scenario")
            for topic in profile.get("excluded_topics", []):
                topic_tokens = tokenize(topic)
                fields = [exhibit.category, *exhibit.tags, exhibit.title, exhibit.description]
                if any(
                    contains_token_phrase(tokenize(field), topic_tokens)
                    or (
                        len(topic_tokens) > 1
                        and set(topic_tokens).issubset(tokenize(field))
                    )
                    for field in fields
                ):
                    errors.append(f"{prefix}: judged exhibit matches excluded topic {topic!r}")
    return errors


def _markdown_report(results: dict[str, Any]) -> str:
    aggregate = results["aggregate"]
    lines = [
        "# Évaluation réelle — moteur d'Ameni",
        "",
        "Résultats produits par `python -m evaluation.ameni.run_evaluation`.",
        "Aucun chiffre n'est saisi manuellement : ce fichier est régénéré depuis les sorties du moteur.",
        "",
        (
            f"- Catalogue : **{results['catalog_size']} expositions** "
            f"({results['historical_count']} historiques, "
            f"{results['fictional_count']} projections fictives)."
        ),
        (
            f"- Scénarios annotés : **{results['scenario_count']}**, dont "
            f"**{results['ranking_scenario_count']} scénarios de classement** et "
            f"**{results['behavior_scenario_count']} cas limites**."
        ),
        (
            f"- Profondeur : **k = {results['top_k']}** ; seuil de pertinence : "
            f"**{results['min_relevance']}** ; graine aléatoire : sans objet "
            "(moteur déterministe)."
        ),
        "",
        "## Comparaison globale",
        "",
        "| Métrique | v1_baseline | v2_diversified | Δ v2 - v1 |",
        "|---|---:|---:|---:|",
    ]
    labels = (
        ("precision_at_k", "Precision@5"),
        ("recall_at_k", "Recall@5"),
        ("ndcg_at_k", "NDCG@5"),
        ("intra_list_diversity", "Diversité intra-liste"),
        ("catalog_coverage", "Couverture du catalogue"),
    )
    for key, label in labels:
        baseline = aggregate["v1_baseline"][key]
        improved = aggregate["v2_diversified"][key]
        lines.append(
            f"| {label} | {baseline:.4f} | {improved:.4f} | {improved - baseline:+.4f} |"
        )
    lines.extend(
        [
            "",
            (
                "La diversité est la distance de Jaccard moyenne entre ensembles de "
                "tags (0 pour une liste de moins de deux fiches). La couverture est la "
                "part des 41 fiches recommandées au moins une fois sur l'ensemble des "
                "scénarios de classement."
            ),
            "",
            "## Validité des contrats",
            "",
            "| Contrôle | v1_baseline | v2_diversified |",
            "|---|---:|---:|",
        ]
    )
    lines.append(
        f"| Statuts attendus respectés | "
        f"{aggregate['v1_baseline']['status_checks_passed']}/{results['scenario_count']} | "
        f"{aggregate['v2_diversified']['status_checks_passed']}/{results['scenario_count']} |"
    )
    lines.append(
        f"| Violations de filtres/contrat | "
        f"{len(results['contract_violations']['v1_baseline'])} | "
        f"{len(results['contract_violations']['v2_diversified'])} |"
    )
    lines.extend(
        [
            "",
            "## Résultats par scénario",
            "",
            "| Scénario | Type | P@5 v1 | P@5 v2 | NDCG@5 v1 | NDCG@5 v2 | Top v2 |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
    )
    for scenario in results["per_scenario"]:
        baseline = scenario["algorithms"]["v1_baseline"]
        improved = scenario["algorithms"]["v2_diversified"]
        top_v2 = ", ".join(improved["recommended_ids"]) or "—"
        lines.append(
            f"| {scenario['id']} | {scenario['kind']} | "
            f"{baseline['precision_at_k']:.3f} | {improved['precision_at_k']:.3f} | "
            f"{baseline['ndcg_at_k']:.3f} | {improved['ndcg_at_k']:.3f} | {top_v2} |"
        )
    lines.extend(
        [
            "",
            "## Limites de cette évaluation",
            "",
            "- Les 30 profils sont des scénarios fictifs annotés pour ce prototype, pas une étude utilisateur.",
            "- Les jugements non listés valent 0 ; les métriques mesurent ce jeu d'essai, pas la satisfaction réelle.",
            "- Le seuil de pertinence est une heuristique bornée, pas une probabilité de satisfaction.",
            "- La diversité ne compense jamais un filtre strict : exclusions, expositions vues et mode historique sont vérifiés séparément.",
            "- Le temps de visite est volontairement ignoré par Ameni : la faisabilité de l'itinéraire appartient à Mariem.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    raw_catalog = _load_json(CATALOG_PATH)
    scenario_data = _load_json(SCENARIOS_PATH)
    scenarios = scenario_data["scenarios"]
    top_k = scenario_data["top_k"]
    min_relevance = 0.15
    catalog = [Exhibit.from_mapping(item) for item in raw_catalog]
    catalog_by_id = {exhibit.exhibit_id: exhibit for exhibit in catalog}

    annotation_errors = _validate_annotations(scenarios, catalog_by_id)
    if annotation_errors:
        print("Annotation errors:")
        for error in annotation_errors:
            print(" -", error)
        return 2

    per_scenario: list[dict[str, Any]] = []
    contract_violations: dict[str, list[str]] = {algorithm: [] for algorithm in ALGORITHMS}
    status_checks_passed = {algorithm: 0 for algorithm in ALGORITHMS}
    coverage_lists: dict[str, list[list[str]]] = {algorithm: [] for algorithm in ALGORITHMS}
    metric_values: dict[str, dict[str, list[float]]] = {
        algorithm: {
            "precision_at_k": [],
            "recall_at_k": [],
            "ndcg_at_k": [],
            "intra_list_diversity": [],
        }
        for algorithm in ALGORITHMS
    }

    for scenario in scenarios:
        scenario_record: dict[str, Any] = {
            "id": scenario["id"],
            "kind": scenario["kind"],
            "description": scenario["description"],
            "algorithms": {},
        }
        for algorithm in ALGORITHMS:
            options = {
                **scenario["options"],
                "algorithm": algorithm,
                "top_k": top_k,
                "min_relevance": min_relevance,
            }
            result = recommend(scenario["profile"], catalog, options)
            repeated = recommend(scenario["profile"], catalog, options)
            if json.dumps(result, sort_keys=True, ensure_ascii=False) != json.dumps(
                repeated, sort_keys=True, ensure_ascii=False
            ):
                contract_violations[algorithm].append(
                    f"{algorithm}/{scenario['id']}: non-deterministic output"
                )
            contract_violations[algorithm].extend(
                _check_output_contract(result, scenario, algorithm)
            )
            if result["status"] == scenario["expected_status"]:
                status_checks_passed[algorithm] += 1
            else:
                contract_violations[algorithm].append(
                    f"{algorithm}/{scenario['id']}: status {result['status']!r}, "
                    f"expected {scenario['expected_status']!r}"
                )
            expected_warning = scenario.get("expected_warning")
            warning_codes = {warning["code"] for warning in result["warnings"]}
            if expected_warning and expected_warning not in warning_codes:
                contract_violations[algorithm].append(
                    f"{algorithm}/{scenario['id']}: missing warning {expected_warning!r}"
                )

            recommended_ids = [
                recommendation["exhibit_id"]
                for recommendation in result["recommendations"]
            ]
            judgments = scenario["judgments"]
            relevant_ids = {
                exhibit_id for exhibit_id, grade in judgments.items() if grade >= 2
            }
            if judgments:
                precision = precision_at_k(recommended_ids, relevant_ids, top_k)
                recall = recall_at_k(recommended_ids, relevant_ids, top_k)
                ndcg = ndcg_at_k(recommended_ids, judgments, top_k)
                diversity = intra_list_diversity(
                    [catalog_by_id[exhibit_id] for exhibit_id in recommended_ids]
                )
                assert recall is not None and ndcg is not None
                metric_values[algorithm]["precision_at_k"].append(precision)
                metric_values[algorithm]["recall_at_k"].append(recall)
                metric_values[algorithm]["ndcg_at_k"].append(ndcg)
                metric_values[algorithm]["intra_list_diversity"].append(diversity)
                coverage_lists[algorithm].append(recommended_ids)
            else:
                precision = recall = ndcg = diversity = 0.0

            scenario_record["algorithms"][algorithm] = {
                "status": result["status"],
                "returned_count": len(recommended_ids),
                "recommended_ids": recommended_ids,
                "precision_at_k": _round(precision),
                "recall_at_k": _round(recall),
                "ndcg_at_k": _round(ndcg),
                "intra_list_diversity": _round(diversity),
            }
        per_scenario.append(scenario_record)

    aggregate: dict[str, Any] = {}
    for algorithm in ALGORITHMS:
        aggregate[algorithm] = {
            key: _round(mean(values))
            for key, values in metric_values[algorithm].items()
        }
        aggregate[algorithm]["catalog_coverage"] = _round(
            catalog_coverage(coverage_lists[algorithm], len(catalog))
        )
        aggregate[algorithm]["covered_exhibit_ids"] = sorted(
            {exhibit_id for recommendations in coverage_lists[algorithm] for exhibit_id in recommendations}
        )
        aggregate[algorithm]["status_checks_passed"] = status_checks_passed[algorithm]

    results = {
        "catalog_size": len(catalog),
        "historical_count": sum(
            exhibit.reality_status == "historical" for exhibit in catalog
        ),
        "fictional_count": sum(
            exhibit.reality_status == "fictional_future" for exhibit in catalog
        ),
        "scenario_count": len(scenarios),
        "ranking_scenario_count": sum(bool(s["judgments"]) for s in scenarios),
        "behavior_scenario_count": sum(not bool(s["judgments"]) for s in scenarios),
        "top_k": top_k,
        "min_relevance": min_relevance,
        "relevance_definition": "grades 2 and 3 are relevant for Precision/Recall; NDCG uses grades 0..3",
        "aggregate": aggregate,
        "contract_violations": contract_violations,
        "per_scenario": per_scenario,
    }

    (OUTPUT_DIR / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUTPUT_DIR / "RESULTS.md").write_text(
        _markdown_report(results), encoding="utf-8"
    )

    print("Ameni evaluation complete")
    for algorithm in ALGORITHMS:
        scores = aggregate[algorithm]
        print(
            f"{algorithm}: P@5={scores['precision_at_k']:.4f} "
            f"R@5={scores['recall_at_k']:.4f} NDCG@5={scores['ndcg_at_k']:.4f} "
            f"ILD={scores['intra_list_diversity']:.4f} "
            f"coverage={scores['catalog_coverage']:.4f} "
            f"status={status_checks_passed[algorithm]}/{len(scenarios)}"
        )
        if contract_violations[algorithm]:
            print(f"  {len(contract_violations[algorithm])} contract violation(s)")
            for violation in contract_violations[algorithm]:
                print("  -", violation)
    print(f"Wrote {OUTPUT_DIR / 'results.json'} and {OUTPUT_DIR / 'RESULTS.md'}")
    return 1 if any(contract_violations.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
