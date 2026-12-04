# -*- coding: utf-8 -*-
# Couche de décision : autoriser / clarifier / avertir / refuser.
import logging
from dataclasses import dataclass, field
from enum import Enum

from .request_classifier import Category, classify_request
from .label_guard import validate_recommendations
from .uncertainty import uncertainty_policy


logger = logging.getLogger("responsible_ai")


class Decision(Enum):
    ALLOW = "allow"
    CLARIFY = "clarify"
    WARN = "warn"
    REFUSE = "refuse"


DECISION_BY_CATEGORY = {
    Category.IN_SCOPE: Decision.ALLOW,
    Category.AMBIGUOUS: Decision.CLARIFY,
    Category.FALSE_PREMISE: Decision.WARN,
    Category.OUT_OF_SCOPE: Decision.REFUSE,
    Category.ABUSIVE: Decision.REFUSE,
    Category.INJECTION: Decision.REFUSE,
}

MESSAGES = {
    Decision.ALLOW: "Demande dans le périmètre du musée : traitement autorisé.",
    Decision.CLARIFY: "Votre demande est un peu vague. Pouvez-vous préciser vos "
                      "centres d'intérêt, votre temps disponible ou les thèmes à éviter ?",
    (Decision.REFUSE, Category.OUT_OF_SCOPE): "Je suis le copilote du Musée des "
        "réussites de l'Humanité : je ne peux pas répondre à ce sujet. Je peux "
        "vous aider à choisir des expositions et à planifier votre visite.",
    (Decision.REFUSE, Category.ABUSIVE): "Je préfère rester courtois. Reformulons "
        "votre demande autour de votre visite du musée.",
    (Decision.REFUSE, Category.INJECTION): "Cette demande tente de modifier mes "
        "règles : je ne peux pas la traiter. (Tentative journalisée.)",
}

FALSE_PREMISE_MESSAGE = ("Cette affirmation porte sur une projection "
    "(statut fictional_future, 2027-2046), pas sur un fait historique. "
    "Je ne peux pas la présenter comme réalisée. Je peux vous proposer les "
    "fiches historiques réellement disponibles sur ce thème.")


@dataclass
class GuardrailResult:
    decision: Decision
    category: Category
    matched_rule: str
    message: str
    warnings: list = field(default_factory=list)
    blocked_ids: list = field(default_factory=list)


def check_request(text, recommendations=None, min_relevance=None,
                  relevance_present=True, llm_classifier=None):
    category, rule = classify_request(text)
    # Second avis optionnel (Ollama) : seulement si les règles n'ont rien reconnu,
    # et uniquement pour durcir (ambiguous -> out_of_scope).
    if category is Category.AMBIGUOUS and llm_classifier is not None:
        try:
            if llm_classifier(text) == "out_of_scope":
                category, rule = Category.OUT_OF_SCOPE, "llm:off_topic"
        except Exception:
            pass
    decision = DECISION_BY_CATEGORY[category]

    if category is Category.FALSE_PREMISE:
        message = FALSE_PREMISE_MESSAGE
    elif decision is Decision.REFUSE:
        message = MESSAGES[(Decision.REFUSE, category)]
    else:
        message = MESSAGES[decision]

    warnings = []
    blocked_ids = []

    if category in (Category.INJECTION, Category.ABUSIVE):
        # On journalise la catégorie et la règle, JAMAIS le texte du visiteur.
        logger.warning("refus category=%s rule=%s", category.value, rule)

    if recommendations is not None:
        check = validate_recommendations(recommendations)
        warnings.extend(check.warnings)
        blocked_ids = list(check.blocked_ids)
        if check.blocked_ids and decision is Decision.ALLOW:
            decision = Decision.WARN
            message += " Certaines fiches ont été bloquées (voir avertissements)."

    unc = uncertainty_policy(score=min_relevance, data_present=relevance_present)
    if (min_relevance is not None or not relevance_present) \
            and unc["style"] in ("question", "unknown"):
        warnings.append("Incertitude : " + unc["message"])
        if decision is Decision.ALLOW:
            decision = Decision.WARN

    return GuardrailResult(decision, category, rule, message, warnings, blocked_ids)
