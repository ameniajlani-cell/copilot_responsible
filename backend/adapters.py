# -*- coding: utf-8 -*-
# ============================================================================
# POINT DE BRANCHEMENT DES MODULES SPÉCIALISTES.
#   - Ameni : recommend() est branché sur ameni_recommender.
#   - Mariem : plan() reste le mock glouton jusqu'à l'intégration du planner.
# Le backend VALIDE ces sorties : une sortie hors contrat est traitée comme une panne.
#
# recommend(profile) -> list[dict]
#   profile = {interests[], excluded_topics[], preferred_depth, time_budget_minutes, visited_exhibits[]}
#   retour  = [{"exhibit_id": str (doit exister dans le catalogue), "rank": int,
#               "score": float 0..1, "reason": str}, ...]
#
# plan(selected, time_budget_minutes) -> dict
#   selected = [{"exhibit_id", "room_id", "visit_duration"}, ...]  (dans l'ordre du classement)
#   retour   = {"itinerary": [{"exhibit_id", "order", "room_id", "visit_duration"}, ...],
#               "total_duration_minutes": int,    # NE DOIT PAS dépasser time_budget_minutes
#               "feasible": bool,                 # False si AUCUN itinéraire valide n'existe sous les contraintes
#                                                  # (garder seulement un sous-ensemble des fiches est normal : l'expliquer dans explanations)
#               "explanations": [str], "warnings": [str]}
#   room_id et visit_duration doivent être ceux du catalogue (pas de données inventées).
# ============================================================================
from ameni_recommender import recommend_for_backend
from .catalogue import load_catalogue


import json
from pathlib import Path
from .planner import planifier_parcours


def recommend(profile):
    # Le catalogue du backend reste la source unique des exhibit_id.
    # Le helper convertit la sortie interne d'Ameni vers le contrat
    # {exhibit_id, rank, score, reason} attendu par backend/app.py.
    return recommend_for_backend(profile, load_catalogue().values(), top_k=5)


def plan(selected, time_budget_minutes):

    chemin = Path(__file__).resolve().parent.parent

    # Charger le graphe du musee
    with open(
        chemin / "data" / "museum_graph.json",
        encoding="utf-8"
    ) as fichier:

        graphe = json.load(fichier)

    catalogue = load_catalogue()

    expositions = []

    # Preparer les expositions
    for i, expo in enumerate(selected):

        fiche = catalogue[expo["exhibit_id"]]

        expositions.append({

            "exhibit_id": expo["exhibit_id"],

            "title": fiche["title"],

            "room_id": expo["room_id"],

            "visit_duration": expo["visit_duration"],

            "reality_status": fiche["reality_status"],

            "score": expo.get("score", 1 / (i + 1))

        })

    # Appeler Dijkstra et Greedy
    resultat = planifier_parcours(

        expositions,

        graphe,

        time_budget_minutes,

        mode="equilibre"

    )

    itineraire = []

    # Respecter le contrat API
    for i, expo in enumerate(resultat["itinerary"]):

        itineraire.append({

            "exhibit_id": expo["exhibit_id"],

            "order": i + 1,

            "room_id": expo["room_id"],

            "visit_duration": expo["visit_duration"]

        })

    # Identifier les expositions retenues
    ids_retenus = {

        expo["exhibit_id"]

        for expo in itineraire

    }

    # Expliquer les expositions non retenues
    for expo in expositions:

        if expo["exhibit_id"] not in ids_retenus:

            resultat["explanations"].append(

                f"L'exposition « {expo['title']} » a été écartée "
                "pour respecter les contraintes du parcours."

            )

    # Retourner le resultat au backend
    return {

        "itinerary": itineraire,

        "total_duration_minutes": resultat["total_duration"],

        "feasible": bool(itineraire),

        "explanations": resultat["explanations"],

        "warnings": resultat["warnings"]

    }