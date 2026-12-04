# -*- coding: utf-8 -*-

import json
from pathlib import Path

from responsible_ai.request_classifier import normalize
from .catalogue import load_catalogue
from .planner import planifier_parcours


# Recommandation des expositions
def recommend(profile):

    cat = load_catalogue()

    interests = {
        normalize(i) for i in profile.get("interests", [])
    }

    excluded = {
        normalize(i) for i in profile.get("excluded_topics", [])
    }

    seen = set(profile.get("visited_exhibits", []))

    scored = []

    for ex in cat.values():

        tags = set(ex["tags"])

        if ex["exhibit_id"] in seen or tags & excluded:
            continue

        overlap = tags & interests

        if overlap:

            scored.append((
                len(overlap) / max(len(interests), 1),
                ex,
                overlap
            ))

    scored.sort(
        key=lambda t: (-t[0], t[1]["exhibit_id"])
    )

    return [
        {
            "exhibit_id": ex["exhibit_id"],
            "rank": i + 1,
            "score": round(sc, 2),
            "reason": "Proposée car vous avez choisi : "
                      + ", ".join(sorted(ov)) + "."
        }

        for i, (sc, ex, ov) in enumerate(scored)
    ]


# Planification du parcours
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