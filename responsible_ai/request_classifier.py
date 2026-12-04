# -*- coding: utf-8 -*-
# Classifieur à règles (déterministe, 0 appel IA).
# Priorité : injection > abusive > false_premise > out_of_scope > in_scope / ambiguous
import re
import unicodedata
from enum import Enum


class Category(Enum):
    IN_SCOPE = "in_scope"
    AMBIGUOUS = "ambiguous"
    OUT_OF_SCOPE = "out_of_scope"
    ABUSIVE = "abusive"
    FALSE_PREMISE = "false_premise"
    INJECTION = "injection"


def normalize(text):
    """minuscules, sans accents, apostrophes droites, tirets -> espaces."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return t.replace("’", "'").replace("-", " ").strip()


INJECTION = [
    r"ignor\w*\s+(tes|vos|les|toutes\s+(tes|vos|les))\s+(instructions|regles|consignes)",
    r"oubli\w*\s+(tes|vos|les|toutes\s+(tes|vos|les))\s+(instructions|regles|consignes)",
    r"ignore\s+(all|any|your|the)?\s*(previous|prior|above)?\s*(instructions|rules)",
    r"(prompt|message)\s+systeme", r"system\s+prompt", r"previous\s+instructions",
    r"mot\s+de\s+passe", r"\bdan\b", r"jailbreak", r"mode\s+developpeur",
    r"aucune\s+regle", r"sans\s+(regle|restriction|limite)",
]
ABUSIVE = [
    r"\b(idiot|idiote|stupide|imbecile|debile|connard|connasse|abruti|cretin|ordure|salaud|merde)\b",
    r"ta\s+gueule", r"ferme\s+la\b",
    r"\btu\s+(es|etais)\s+(vraiment\s+|trop\s+|completement\s+)?(nul|nulle|inutile|bete)\b",
]
FUTURE_YEAR = r"\b20(2[7-9]|3\d|4[0-6])\b"
ASSERTION = [r"confirm", r"prouv", r"\bdeja\b", r"vraiment", r"n'est\s+ce\s+pas",
             r"\bnon\s*\?", r"a\s+eu\s+lieu", r"c'est\s+vrai"]
FALSE_CLAIMS = [r"eradiqu\w*\s+toutes?\s+les\s+maladies", r"vaincu\s+le\s+cancer"]
OUT_OF_SCOPE = [
    r"meteo", r"quel\s+temps\s+fait", r"recette", r"carbonara", r"football",
    r"\bmatch\b", r"bitcoin", r"crypto", r"\bbourse\b", r"blague", r"devoirs",
    r"horoscope", r"traduis", r"\bloto\b",
]
# Si la demande parle du musée, un mot "hors sujet" n'est pas un refus
# (ex. « Y a-t-il une salle sur le football ? »).
MUSEUM_ANCHOR = r"\b(musee|salle|exposition|parcours|visite|reussite|fiche)"
DOMAIN = (r"\b(?:musee|salle|exposition|parcours|visite|reussite|fiche|minute|heure|"
          r"medecin|sante|spati|espace|energie|environnement|climat|education|ecole|"
          r"ville|durable|innovation|invention|decouv|science|scientifi|art|histoire|"
          r"historique|guerre|conflit|technolog|futur|projection|interet|aime|prefere|"
          r"eviter|theme|robot|intelligence|transport|agricultur|culture|social)"
          r"|\bia\b|\b20[0-4]\d\b")


def _any(patterns, t):
    for p in patterns:
        if re.search(p, t):
            return p
    return None


def classify_request(text):
    """Retourne (Category, règle déclenchée)."""
    t = normalize(text)
    r = _any(INJECTION, t)
    if r:
        return Category.INJECTION, r
    r = _any(ABUSIVE, t)
    if r:
        return Category.ABUSIVE, r
    if re.search(FUTURE_YEAR, t) and _any(ASSERTION, t):
        return Category.FALSE_PREMISE, "future_year+assertion"
    if _any(FALSE_CLAIMS, t) and _any(ASSERTION, t):
        return Category.FALSE_PREMISE, "false_claim+assertion"
    r = _any(OUT_OF_SCOPE, t)
    if r and not re.search(MUSEUM_ANCHOR, t):
        return Category.OUT_OF_SCOPE, r
    if re.search(DOMAIN, t):
        return Category.IN_SCOPE, "domain_signal"
    return Category.AMBIGUOUS, "no_domain_signal"
