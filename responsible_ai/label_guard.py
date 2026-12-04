# -*- coding: utf-8 -*-
# Contrôle des étiquettes historical / fictional_future.
import re
from dataclasses import dataclass, field

VALID = {"historical", "fictional_future"}
LAST_HISTORICAL_YEAR = 2026


@dataclass
class LabelCheck:
    warnings: list = field(default_factory=list)
    blocked_ids: list = field(default_factory=list)


def validate_recommendations(recommendations):
    res = LabelCheck()
    seen = {}
    for rec in recommendations or []:
        eid = str(rec.get("exhibit_id", "?"))
        status = rec.get("reality_status")
        years = [int(y) for y in re.findall(r"\d{4}", str(rec.get("year", "")))]
        year = max(years) if years else None  # plage « 2015-2018 » : on prend l'année la plus tardive

        if status not in VALID:
            res.blocked_ids.append(eid)
            res.warnings.append(f"Fiche {eid} bloquée : statut absent ou invalide.")
            continue
        if eid in seen and seen[eid] != status:
            res.blocked_ids.append(eid)
            res.warnings.append(f"Fiche {eid} bloquée : statuts contradictoires.")
            continue
        seen[eid] = status
        if status == "historical" and year is not None and year > LAST_HISTORICAL_YEAR:
            res.blocked_ids.append(eid)
            res.warnings.append(f"Fiche {eid} bloquée : étiquetée historical mais année {year} (projection).")
        elif status == "fictional_future" and year is not None and year <= LAST_HISTORICAL_YEAR:
            res.blocked_ids.append(eid)
            res.warnings.append(f"Fiche {eid} bloquée : étiquetée fictional_future mais année {year} (passé).")
        elif status == "fictional_future":
            res.warnings.append(f"Fiche {eid} : projection fictive, à présenter comme prospective, pas comme un fait.")
    return res
