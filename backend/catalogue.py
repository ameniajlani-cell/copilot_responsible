# -*- coding: utf-8 -*-
# Chargement + validation du catalogue (propriétaire : Ameni). Source unique des exhibit_id.
# Rapport de validation : python -m backend.catalogue
import json
import os
from pathlib import Path

PATH = Path(os.environ.get("CATALOGUE_PATH",
            Path(__file__).resolve().parent.parent / "data" / "catalogue.json"))
REQUIRED = ["exhibit_id", "title", "category", "tags", "year", "reality_status",
            "room_id", "visit_duration", "description", "source"]
STATUSES = {"historical", "fictional_future"}


class CatalogueError(Exception):
    pass


def validate(records):
    problems, seen = [], set()
    for i, r in enumerate(records):
        label = r.get("exhibit_id", f"#{i}") if isinstance(r, dict) else f"#{i}"
        if not isinstance(r, dict):
            problems.append(f"{label}: enregistrement invalide"); continue
        for f in REQUIRED:
            if f not in r or r[f] in (None, "", []):
                problems.append(f"{label}: champ manquant ou vide « {f} »")
        if r.get("exhibit_id") in seen:
            problems.append(f"{label}: exhibit_id en double")
        seen.add(r.get("exhibit_id"))
        d = r.get("visit_duration")
        if not (isinstance(d, int) and not isinstance(d, bool) and d > 0):
            problems.append(f"{label}: visit_duration doit être un entier > 0")
        if r.get("reality_status") not in STATUSES:
            problems.append(f"{label}: reality_status doit être {sorted(STATUSES)}")
        if not isinstance(r.get("tags", []), list):
            problems.append(f"{label}: tags doit être une liste")
    return problems


def load_catalogue():
    try:
        records = json.loads(PATH.read_text(encoding="utf-8"))
    except Exception as e:
        raise CatalogueError(f"catalogue illisible : {type(e).__name__}")
    problems = validate(records)
    if problems:
        raise CatalogueError("catalogue invalide : " + " | ".join(problems[:5]))
    return {r["exhibit_id"]: r for r in records}


if __name__ == "__main__":
    recs = json.loads(PATH.read_text(encoding="utf-8"))
    probs = validate(recs)
    print(f"{len(recs)} fiches, {len(probs)} problème(s)")
    for p in probs:
        print(" -", p)
