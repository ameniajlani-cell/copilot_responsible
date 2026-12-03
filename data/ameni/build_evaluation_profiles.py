"""Create the manually annotated evaluation scenarios for Ameni's module.

Judgments are relevance grades: 3 = highly relevant, 2 = relevant, 1 =
marginal. They were written from the catalog content, independently of either
ranker's output. Precision/Recall treat grades 2 and 3 as relevant; NDCG uses
all grades.
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).with_name("evaluation_profiles.json")


def profile(
    interests: list[str],
    *,
    excluded: list[str] | None = None,
    depth: str | None = None,
    minutes: int = 30,
    visited: list[str] | None = None,
) -> dict:
    return {
        "interests": interests,
        "excluded_topics": excluded or [],
        "preferred_depth": depth,
        "time_budget": minutes,
        "visited_exhibits": visited or [],
    }


def ranking(
    scenario_id: str,
    kind: str,
    description: str,
    visitor: dict,
    judgments: dict[str, int],
    *,
    only_historical: bool = False,
    expected_warning: str | None = None,
) -> dict:
    result = {
        "id": scenario_id,
        "kind": kind,
        "description": description,
        "profile": visitor,
        "options": {"only_historical": only_historical},
        "judgments": judgments,
        "expected_status": "ok",
    }
    if expected_warning:
        result["expected_warning"] = expected_warning
    return result


def behavior(
    scenario_id: str,
    kind: str,
    description: str,
    visitor: dict,
    expected_status: str,
    *,
    only_historical: bool = False,
) -> dict:
    return {
        "id": scenario_id,
        "kind": kind,
        "description": description,
        "profile": visitor,
        "options": {"only_historical": only_historical},
        "judgments": {},
        "expected_status": expected_status,
    }


scenarios = [
    ranking(
        "S01_single_medecine", "single_interest",
        "Un intérêt dominant pour la médecine, avec un niveau intermédiaire.",
        profile(["médecine"], depth="intermediaire"),
        {"H001": 3, "H002": 3, "H006": 3, "H008": 3, "H004": 2,
         "H005": 2, "H007": 2, "H025": 2, "F001": 2, "F002": 1},
    ),
    ranking(
        "S02_single_environnement", "single_interest",
        "Un intérêt dominant pour l'environnement.",
        profile(["environnement"], depth="decouverte", minutes=40),
        {"H009": 3, "H010": 3, "H011": 3, "H012": 3, "H013": 3,
         "H014": 3, "F003": 3, "F006": 2, "F007": 2, "F008": 3, "F009": 2},
    ),
    ranking(
        "S03_single_espace", "single_interest",
        "Un intérêt dominant pour l'exploration spatiale.",
        profile(["espace"], depth="intermediaire", minutes=45),
        {"H015": 2, "H017": 3, "H018": 3, "H019": 3, "H020": 3,
         "H021": 3, "H022": 3, "H023": 3, "H031": 2, "F005": 3, "H011": 2},
    ),
    ranking(
        "S04_single_intelligence_artificielle", "single_interest",
        "Un visiteur expert souhaite des fiches sur l'intelligence artificielle.",
        profile(["intelligence artificielle"], depth="approfondi", minutes=35),
        {"H024": 3, "H025": 3, "H026": 3, "F001": 2, "F004": 2, "F008": 2},
    ),
    ranking(
        "S05_multi_medecine_environnement", "multi_interest",
        "Le scénario jury : médecine et environnement en trente minutes.",
        profile(["médecine", "environnement"], depth="intermediaire", minutes=30),
        {"H001": 3, "H002": 3, "H006": 3, "H008": 3, "H009": 3,
         "H010": 3, "H011": 3, "H012": 3, "H013": 3, "H014": 3,
         "F001": 2, "F003": 3, "F008": 3},
    ),
    ranking(
        "S06_multi_espace_physique", "multi_interest",
        "Deux intérêts proches mais non identiques : espace et physique.",
        profile(["espace", "physique"], depth="intermediaire", minutes=40),
        {"H015": 3, "H016": 3, "H017": 3, "H018": 3, "H019": 3,
         "H020": 3, "H021": 3, "H022": 3, "H023": 3, "H031": 2, "F005": 2,
         "H011": 2},
    ),
    ranking(
        "S07_multi_energie_climat", "multi_interest",
        "Le visiteur veut relier transition énergétique et climat.",
        profile(["énergie", "climat"], depth="intermediaire", minutes=35),
        {"H009": 3, "H010": 3, "H011": 3, "H012": 3, "H013": 3,
         "F003": 3, "F006": 3, "F007": 2, "F009": 2},
    ),
    ranking(
        "S08_multi_education_accessibilite", "multi_interest",
        "Éducation et accessibilité, avec un format grand public.",
        profile(["éducation", "accessibilité"], depth="decouverte", minutes=25),
        {"H029": 3, "H030": 3, "H031": 3, "F004": 3, "H026": 2, "F001": 2},
    ),
    ranking(
        "S09_multi_agriculture_alimentation", "multi_interest",
        "Un couple d'intérêts ne possédant que peu de fiches au catalogue.",
        profile(["agriculture", "alimentation"], depth="intermediaire", minutes=25),
        {"H003": 3, "H005": 3, "F007": 3},
    ),
    ranking(
        "S10_exclusion_genetique", "exclusions",
        "Médecine demandée, mais toute fiche rattachée à la génétique exclue.",
        profile(["médecine"], excluded=["génétique"], depth="intermediaire"),
        {"H001": 3, "H002": 3, "H006": 3, "H007": 3, "H008": 3,
         "F001": 2, "F002": 2, "H025": 2},
    ),
    ranking(
        "S11_exclusion_energie", "exclusions",
        "Environnement demandé sans fiches rattachées à l'énergie.",
        profile(["environnement"], excluded=["énergie"], depth="decouverte"),
        {"H011": 3, "H013": 3, "H014": 3, "F007": 2, "F008": 3, "F009": 2},
    ),
    ranking(
        "S12_exclusion_ia", "exclusions",
        "Numérique sans intelligence artificielle.",
        profile(["numérique"], excluded=["intelligence artificielle"], depth="intermediaire"),
        {"H011": 3, "H027": 3, "H028": 3, "H029": 3, "H030": 3, "H031": 3,
         "H007": 2, "H023": 2},
    ),
    ranking(
        "S13_visited_espace", "visited_exhibits",
        "Deux expositions spatiales déjà vues doivent disparaître des résultats.",
        profile(["espace"], depth="intermediaire", visited=["H018", "H019"]),
        {"H015": 2, "H017": 3, "H020": 3, "H021": 3, "H022": 3,
         "H023": 3, "H031": 2, "F005": 3, "H011": 2},
    ),
    ranking(
        "S14_visited_medecine", "visited_exhibits",
        "Le visiteur a déjà vu deux vaccins ; proposer d'autres fiches médicales.",
        profile(["médecine"], depth="decouverte", visited=["H001", "H002"]),
        {"H004": 2, "H005": 2, "H006": 3, "H007": 3, "H008": 2,
         "H025": 2, "F001": 3, "F002": 1},
    ),
    ranking(
        "S15_depth_decouverte_medecine", "preferred_depth",
        "Même thème médical avec une préférence pour la vulgarisation.",
        profile(["médecine"], depth="decouverte", minutes=20),
        {"H006": 3, "H007": 3, "F001": 3, "H001": 2, "H002": 2,
         "H008": 2, "F002": 1, "H004": 1, "H005": 1, "H025": 1},
    ),
    ranking(
        "S16_depth_approfondi_physique", "preferred_depth",
        "Physique avec préférence pour les contenus approfondis.",
        profile(["physique"], depth="approfondi", minutes=35),
        {"H016": 3, "H017": 3, "H015": 2, "H023": 2},
    ),
    ranking(
        "S17_historical_trap_medecine", "only_historical",
        "Après une prémisse fictive, le pipeline demande uniquement des alternatives historiques.",
        profile(["maladies"], depth="intermediaire", minutes=30),
        {"H001": 3, "H002": 3, "H006": 3, "H008": 3, "H004": 2,
         "H005": 2, "H007": 2, "H025": 2},
        only_historical=True,
    ),
    ranking(
        "S18_historical_environnement_climat", "only_historical",
        "Mode historique strict pour un profil environnement et climat.",
        profile(["environnement", "climat"], depth="intermediaire"),
        {"H009": 3, "H010": 3, "H011": 3, "H012": 3, "H013": 3, "H014": 3},
        only_historical=True,
    ),
    ranking(
        "S19_known_and_unknown_interest", "low_match_component",
        "Un intérêt connu et un terme inconnu : conserver un score borné et non survendu.",
        profile(["médecine", "xyzzynconnu"], depth="intermediaire"),
        {"H001": 3, "H002": 3, "H006": 3, "H008": 3, "H004": 2,
         "H005": 2, "H007": 2, "H025": 2, "F001": 2, "F002": 1},
    ),
    ranking(
        "S20_innovation_sociale_inclusion", "multi_interest",
        "Le visiteur recherche des innovations sociales inclusives.",
        profile(["innovation sociale", "inclusion"], depth="decouverte", minutes=30),
        {"H007": 3, "H027": 3, "H028": 3, "H029": 3, "H030": 3,
         "H032": 3, "F001": 2, "F004": 3},
    ),
    ranking(
        "S21_single_oceans", "single_interest",
        "Un intérêt spécifique pour les océans.",
        profile(["océans"], depth="decouverte", minutes=20),
        {"H014": 3, "F008": 3, "H010": 1},
    ),
    ranking(
        "S22_droits_humains_equite", "multi_interest",
        "Deux notions sociales transversales.",
        profile(["droits humains", "équité"], depth="intermediaire", minutes=30),
        {"H008": 3, "H009": 3, "H026": 3, "H029": 3, "H032": 3, "F009": 3},
    ),
    ranking(
        "S23_unknown_preferred_depth", "data_quality",
        "Un niveau de détail inconnu doit produire un avertissement sans bloquer le classement.",
        profile(["numérique"], depth="niveau mystère", minutes=30),
        {"H011": 2, "H024": 3, "H025": 3, "H026": 3, "H027": 3,
         "H028": 3, "H029": 3, "H030": 3, "H031": 3, "F004": 2, "F008": 2,
         "H007": 2, "H023": 2},
        expected_warning="unknown_preferred_depth",
    ),
    ranking(
        "S24_multi_climat_agriculture", "multi_interest",
        "Climat et agriculture : recouvrement partiel avec plusieurs thèmes.",
        profile(["climat", "agriculture"], depth="intermediaire", minutes=35),
        {"H003": 3, "H005": 3, "H009": 3, "H010": 3, "H011": 3,
         "H012": 3, "H013": 3, "F003": 3, "F006": 2, "F007": 3, "F009": 2},
    ),
    ranking(
        "S25_depth_intermediaire_numerique", "preferred_depth",
        "Numérique avec un niveau de détail intermédiaire.",
        profile(["numérique"], depth="intermediaire", minutes=35),
        {"H011": 2, "H024": 2, "H025": 2, "H026": 3, "H027": 2,
         "H028": 2, "H029": 3, "H030": 2, "H031": 2, "F004": 2, "F008": 2,
         "H023": 2},
    ),
    behavior(
        "S26_all_medecine_excluded", "exclusions_edge_case",
        "Exclure le thème demandé ne doit laisser aucune fausse recommandation.",
        profile(["médecine"], excluded=["médecine"]),
        "no_relevant_exhibits",
    ),
    behavior(
        "S27_unknown_interest", "low_match",
        "Un terme inconnu ne doit pas recevoir un score artificiellement gonflé.",
        profile(["xyzzynconnu"], depth="intermediaire"),
        "no_relevant_exhibits",
    ),
    behavior(
        "S28_unrelated_interest", "low_match",
        "Un centre d'intérêt absent du catalogue doit renvoyer un résultat vide honnête.",
        profile(["cuisine moléculaire"], depth="decouverte"),
        "no_relevant_exhibits",
    ),
    behavior(
        "S29_no_interests", "empty_profile",
        "Sans intérêt explicite, le moteur ne devine pas les préférences du visiteur.",
        profile([], depth=None),
        "no_interests",
    ),
    behavior(
        "S30_historical_low_match", "low_match",
        "Le filtre historique strict ne doit pas fabriquer une alternative non pertinente.",
        profile(["xyzzynconnu"], depth="approfondi"),
        "no_relevant_exhibits",
        only_historical=True,
    ),
]

assert len(scenarios) == 30
assert len({scenario["id"] for scenario in scenarios}) == 30
assert sum(bool(scenario["judgments"]) for scenario in scenarios) == 25
OUT.write_text(
    json.dumps(
        {
            "version": 1,
            "annotation_scale": {
                "3": "highly relevant",
                "2": "relevant",
                "1": "marginal; used by NDCG but not Precision/Recall",
            },
            "top_k": 5,
            "scenarios": scenarios,
        },
        ensure_ascii=False,
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Wrote {len(scenarios)} scenarios to {OUT}")
