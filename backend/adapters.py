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


def recommend(profile):
    # Le catalogue du backend reste la source unique des exhibit_id.
    # Le helper convertit la sortie interne d'Ameni vers le contrat
    # {exhibit_id, rank, score, reason} attendu par backend/app.py.
    return recommend_for_backend(profile, load_catalogue().values(), top_k=5)


def plan(selected, time_budget_minutes):
    used, kept = 0, []
    for ex in selected:  # glouton par rang
        if used + ex["visit_duration"] <= time_budget_minutes:
            kept.append(ex); used += ex["visit_duration"]
    kept.sort(key=lambda e: e["room_id"])  # regroupe par salle
    dropped = [e["exhibit_id"] for e in selected if e not in kept]
    return {"itinerary": [{"exhibit_id": e["exhibit_id"], "order": i + 1,
                           "room_id": e["room_id"], "visit_duration": e["visit_duration"]}
                          for i, e in enumerate(kept)],
            "total_duration_minutes": used, "feasible": bool(kept),
            "explanations": [f"{e} écartée : elle dépasserait le temps disponible." for e in dropped],
            "warnings": []}
