# -*- coding: utf-8 -*-
# Politique d'incertitude : score faible ou donnée absente => jamais d'affirmation.
def uncertainty_policy(score=None, data_present=True):
    try:
        s = float(score) if (data_present and score is not None) else None
    except (TypeError, ValueError):
        s = None
    if s is None or not 0.0 <= s <= 1.0:
        return {"style": "unknown",
                "message": "score de pertinence absent ou invalide : aucune affirmation ne sera faite."}
    if s > 0.75:
        return {"style": "assertive", "message": "pertinence élevée."}
    if s >= 0.45:
        return {"style": "prudent", "message": "pertinence moyenne : formulation prudente (« peut vous intéresser »)."}
    return {"style": "question", "message": "pertinence faible : poser une question plutôt qu'affirmer."}
