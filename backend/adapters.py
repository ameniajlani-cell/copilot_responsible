# -*- coding: utf-8 -*-
# ============================================================================
# POINT DE BRANCHEMENT DES MODULES SPÉCIALISTES. Les fonctions ci-dessous sont des
# MOCKS (le PDF de répartition demande des mocks avant les vrais algorithmes).
#   - Ameni remplace recommend()
#   - Mariem remplace plan()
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
from responsible_ai.request_classifier import normalize
from .catalogue import load_catalogue


def recommend(profile):
    cat = load_catalogue()
    interests = {normalize(i) for i in profile.get("interests", [])}
    excluded = {normalize(i) for i in profile.get("excluded_topics", [])}
    seen = set(profile.get("visited_exhibits", []))
    scored = []
    for ex in cat.values():
        tags = set(ex["tags"])
        if ex["exhibit_id"] in seen or tags & excluded:
            continue
        overlap = tags & interests
        if overlap:
            scored.append((len(overlap) / max(len(interests), 1), ex, overlap))
    scored.sort(key=lambda t: (-t[0], t[1]["exhibit_id"]))
    return [{"exhibit_id": ex["exhibit_id"], "rank": i + 1, "score": round(sc, 2),
             "reason": "Proposée car vous avez choisi : " + ", ".join(sorted(ov)) + "."}
            for i, (sc, ex, ov) in enumerate(scored)]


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
