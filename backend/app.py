# -*- coding: utf-8 -*-

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path
from typing import Annotated, List, Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from responsible_ai import check_request, Decision, Category
from responsible_ai.interest_extractor import extract_interests
from responsible_ai.label_guard import validate_recommendations
from responsible_ai.uncertainty import uncertainty_policy
from responsible_ai.llm_fallback import ollama_second_opinion, OLLAMA_MODEL

from . import adapters
from .catalogue import load_catalogue, CatalogueError


log = logging.getLogger("backend")

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Copilote du Musée des réussites de l'Humanité")


_origins = [
    o.strip()
    for o in os.environ.get(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:5500,http://localhost:5173"
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)

MODULE_TIMEOUT = float(os.environ.get("MODULE_TIMEOUT", "5"))

_pool = ThreadPoolExecutor(max_workers=4)

Short = Annotated[
    str,
    StringConstraints(min_length=1, max_length=80)
]


class VisitPlanRequest(BaseModel):

    text: str = Field("", max_length=500)

    interests: List[Short] = Field(
        default_factory=list,
        max_length=20
    )

    excluded_topics: List[Short] = Field(
        default_factory=list,
        max_length=20
    )

    preferred_depth: Literal[
        "beginner",
        "standard",
        "detailed"
    ] = "standard"

    time_budget_minutes: int = Field(
        ...,
        ge=1,
        le=600
    )

    visited_exhibits: List[str] = Field(
        default_factory=list,
        max_length=100
    )


class ModuleError(Exception):
    pass


def _use_ollama():

    return os.environ.get("USE_OLLAMA", "1") == "1"


def _call(fn, *args):

    fut = _pool.submit(fn, *args)

    try:

        return fut.result(timeout=MODULE_TIMEOUT)

    except FutureTimeout:

        raise ModuleError("délai dépassé")

    except Exception as e:

        raise ModuleError(type(e).__name__)


def _response(
    status,
    message="",
    recs=None,
    itinerary=None,
    total=0,
    warnings=None,
    explanations=None
):

    return {
        "status": status,
        "message": message,
        "recommendations": recs or [],
        "itinerary": itinerary or [],
        "total_duration_minutes": total,
        "warnings": warnings or [],
        "explanations": explanations or []
    }


# Validation des recommandations

def _check_recs(raw, cat):

    if not isinstance(raw, list):

        raise ModuleError("recommandeur : liste attendue")

    items = []
    seen = set()
    unknown = []

    for pos, r in enumerate(raw):

        if (
            not isinstance(r, dict)
            or not isinstance(r.get("exhibit_id"), str)
        ):

            raise ModuleError(
                "recommandeur : exhibit_id manquant"
            )

        sc = r.get("score")

        if sc is not None and (
            isinstance(sc, bool)
            or not isinstance(sc, (int, float))
            or not 0 <= sc <= 1
        ):

            raise ModuleError(
                "recommandeur : score invalide"
            )

        eid = r["exhibit_id"]

        if eid in seen:
            continue

        seen.add(eid)

        if eid not in cat:

            unknown.append(eid)

            continue

        rank = (
            r.get("rank")
            if isinstance(r.get("rank"), int)
            else pos + 1
        )

        items.append((
            rank,
            eid,
            sc,
            r.get("reason") or ""
        ))

    items.sort(key=lambda t: t[0])

    return items, unknown


# Validation du parcours

def _check_plan(raw, selected, budget):

    ids = {
        s["exhibit_id"]: s
        for s in selected
    }

    if (
        not isinstance(raw, dict)
        or not isinstance(raw.get("itinerary"), list)
    ):

        raise ModuleError(
            "planificateur : itinéraire manquant"
        )

    seen = set()

    stops = []

    for st in raw["itinerary"]:

        if (
            not isinstance(st, dict)
            or st.get("exhibit_id") not in ids
            or st["exhibit_id"] in seen
        ):

            raise ModuleError(
                "planificateur : fiche inconnue ou en double"
            )

        ref = ids[st["exhibit_id"]]

        if (
            st.get("room_id") != ref["room_id"]
            or st.get("visit_duration") != ref["visit_duration"]
        ):

            raise ModuleError(
                "planificateur : salle ou durée différente du catalogue"
            )

        if not isinstance(st.get("order"), int):

            raise ModuleError(
                "planificateur : ordre invalide"
            )

        seen.add(st["exhibit_id"])

        stops.append(st)

    stops.sort(key=lambda s: s["order"])

    total = raw.get("total_duration_minutes")

    if not isinstance(total, int) or isinstance(total, bool):

        total = sum(
            s["visit_duration"]
            for s in stops
        )

    if (
        total > budget
        or sum(s["visit_duration"] for s in stops) > budget
    ):

        raise ModuleError(
            "planificateur : dépasse le temps disponible"
        )

    return (
        stops,
        total,
        bool(raw.get("feasible", True)),
        list(raw.get("explanations", [])),
        list(raw.get("warnings", []))
    )


# Construction du parcours

def build_plan(v: VisitPlanRequest):

    # 1. Charger le catalogue

    try:

        cat = load_catalogue()

    except CatalogueError as e:

        log.error("catalogue: %s", e)

        return _response(
            "unavailable",
            "Le catalogue des expositions est indisponible."
        )


    # 2. Controle de securite

    for item in [*v.interests, *v.excluded_topics]:

        r = check_request(item)

        if r.category in (
            Category.INJECTION,
            Category.ABUSIVE
        ):

            return _response(
                "refused",
                r.message
            )

    text = v.text.strip()

    up = None

    if text:

        up = check_request(
            text,
            llm_classifier=(
                ollama_second_opinion
                if _use_ollama()
                else None
            )
        )

        if up.decision is Decision.REFUSE:

            return _response(
                "refused",
                up.message
            )

        if (
            up.decision is Decision.CLARIFY
            and not v.interests
        ):

            return _response(
                "needs_clarification",
                up.message
            )

    elif not v.interests:

        return _response(
            "needs_clarification",
            check_request("").message
        )

    false_premise = (
        up is not None
        and up.category is Category.FALSE_PREMISE
    )

    message = up.message if false_premise else ""


    # 3. Extraire les centres d'interet

    effective_interests = list(v.interests)

    if not effective_interests and text:

        effective_interests = extract_interests(text)

    for item in effective_interests:

        r = check_request(item)

        if r.category in (
            Category.INJECTION,
            Category.ABUSIVE
        ):

            return _response(
                "refused",
                r.message
            )

    if not effective_interests:

        return _response(
            "needs_clarification",
            "Je n'ai pas identifié vos centres d'intérêt. "
            "Pouvez-vous préciser les thèmes que vous souhaitez découvrir ?"
        )

    partial_reasons = []


    # 4. Recommandation d'Ameni

    profile = v.model_dump(exclude={"text"})

    profile["interests"] = effective_interests

    try:

        items, unknown = _check_recs(
            _call(adapters.recommend, profile),
            cat
        )

    except ModuleError as e:

        log.error("recommandeur: %s", e)

        return _response(
            "unavailable",
            "Le moteur de recommandation est indisponible."
        )

    warnings = []

    if unknown:

        warnings.append(
            f"{len(unknown)} fiche(s) recommandée(s) "
            "absente(s) du catalogue ont été ignorées."
        )

        partial_reasons.append("unknown_ids")


    # 5. Controle des fiches et de l'incertitude

    cands = [
        {
            **cat[eid],
            "score": sc,
            "reason": reason
        }

        for _, eid, sc, reason in items
    ]

    check = validate_recommendations(cands)

    warnings += check.warnings

    if check.blocked_ids:

        partial_reasons.append("blocked")

    cands = [
        c for c in cands
        if c["exhibit_id"] not in check.blocked_ids
    ]

    if false_premise:

        cands = [
            c for c in cands
            if c["reality_status"] == "historical"
        ]

        partial_reasons.append("false_premise")

    if not cands:

        return _response(
            "partial",
            message or "Aucune fiche fiable ne correspond à votre demande.",
            warnings=warnings
        )

    scores = [
        c["score"]
        for c in cands
        if c["score"] is not None
    ]

    unc = uncertainty_policy(
        score=min(scores) if scores else None,
        data_present=bool(scores)
    )

    if unc["style"] in ("question", "unknown"):

        warnings.append(
            "Incertitude : " + unc["message"]
        )


    # 6. Preparer les recommandations

    recs = [

        {
            "exhibit_id": c["exhibit_id"],
            "rank": i + 1,
            "explanation": c["reason"],
            "title": c["title"],
            "category": c["category"],
            "reality_status": c["reality_status"],
            "year": c["year"],
            "score": c["score"]
        }

        for i, c in enumerate(cands)

    ]

    explanations = [
        c["reason"]
        for c in cands
        if c["reason"]
    ]


    # 7. Planification du parcours (Mariem)
    # Transmission des scores calcules par Ameni

    selected = [

        {
            "exhibit_id": c["exhibit_id"],

            "room_id": c["room_id"],

            "visit_duration": c["visit_duration"],

            "score": (
                c["score"]
                if c["score"] is not None
                else 1 / (i + 1)
            )
        }

        for i, c in enumerate(cands)

    ]

    try:

        stops, total, feasible, p_expl, p_warn = _check_plan(

            _call(
                adapters.plan,
                selected,
                v.time_budget_minutes
            ),

            selected,

            v.time_budget_minutes

        )

    except ModuleError as e:

        log.error("planificateur: %s", e)

        warnings.append(
            "Le planificateur de parcours est indisponible : "
            "aucun itinéraire n'est proposé."
        )

        return _response(
            "partial",
            message,
            recs,
            [],
            0,
            warnings,
            explanations
        )


    # 8. Construire l'itineraire final

    titles = {
        c["exhibit_id"]: c["title"]
        for c in cands
    }

    itinerary = [

        {
            "exhibit_id": s["exhibit_id"],

            "order": i + 1,

            "room_id": s["room_id"],

            "visit_duration": s["visit_duration"],

            "title": titles[s["exhibit_id"]]
        }

        for i, s in enumerate(stops)

    ]

    warnings += p_warn

    explanations += p_expl

    if not feasible or not stops:

        partial_reasons.append("infeasible")

        warnings.append(
            "Le temps disponible ne permet pas de "
            "composer un parcours avec ces expositions."
        )

    status = "partial" if partial_reasons else "success"

    return _response(
        status,
        message,
        recs,
        itinerary,
        total,
        warnings,
        explanations
    )


# API de generation du parcours

@app.post("/api/visit-plan")
def visit_plan(v: VisitPlanRequest):

    t0 = time.time()

    res = build_plan(v)

    log.info(
        "visit-plan status=%s recs=%d ms=%d",
        res["status"],
        len(res["recommendations"]),
        (time.time() - t0) * 1000
    )

    return res


# Verification de l'etat du serveur

@app.get("/api/health")
def health():

    try:

        n = len(load_catalogue())

        cat_ok = True

    except CatalogueError:

        n = 0

        cat_ok = False

    return {
        "ok": cat_ok,
        "catalogue_ok": cat_ok,
        "catalogue_size": n,
        "ollama_enabled": _use_ollama(),
        "ollama_model": OLLAMA_MODEL
    }


# Connexion du frontend au backend

_front = (
    Path(__file__).resolve().parent.parent / "frontend"
)

if _front.is_dir():

    app.mount(
        "/",
        StaticFiles(
            directory=_front,
            html=True
        ),
        name="frontend"
    )