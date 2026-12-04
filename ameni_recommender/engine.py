"""Ameni's stateless, content-based exhibit recommendation engine.

The module deliberately stops at ranked candidates.  It does not build a route,
store visitor data, call an LLM, or make Responsible-AI allow/refuse decisions.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from .models import Exhibit, RecommendationOptions, VisitorProfile
from .text import (
    DEPTH_VALUES,
    canonical_concept,
    canonical_depth,
    concept_token_sets,
    concept_tokens_present,
    expand_interest,
    normalize_text,
    phrase_features,
)

INTEREST_WEIGHT = 0.78
DEPTH_WEIGHT = 0.12
NOVELTY_WEIGHT = 0.10
MIN_INTEREST_MATCH = 0.20


@dataclass(frozen=True, slots=True)
class _Candidate:
    exhibit: Exhibit
    relevance: float
    breakdown: dict[str, Any]
    reasons: tuple[str, ...]
    interest_score: float = 0.0
    mmr_score: float | None = None
    max_similarity_to_previous: float | None = None


class _MetadataTfidfIndex:
    """Tiny TF-IDF index over category/tag metadata only (not document RAG)."""

    def __init__(self, exhibits: tuple[Exhibit, ...]) -> None:
        self._document_features = [self._features_for(exhibit) for exhibit in exhibits]
        document_frequency: Counter[str] = Counter()
        for features in self._document_features:
            document_frequency.update(features.keys())
        count = len(exhibits)
        self._idf = {
            feature: math.log((1 + count) / (1 + frequency)) + 1.0
            for feature, frequency in document_frequency.items()
        }
        self._unknown_idf = math.log(1 + count) + 1.0
        self._document_vectors = [
            self._make_vector(features) for features in self._document_features
        ]

    @staticmethod
    def _features_for(exhibit: Exhibit) -> dict[str, float]:
        features: dict[str, float] = {}
        category_features = set(phrase_features(canonical_concept(exhibit.category)))
        for feature in category_features:
            features[feature] = features.get(feature, 0.0) + 2.0
        for alias_set in concept_token_sets(exhibit.category):
            for feature in alias_set - category_features:
                features[feature] = features.get(feature, 0.0) + 2.0
        for tag in exhibit.tags:
            tag_features = set(phrase_features(canonical_concept(tag)))
            for feature in tag_features:
                features[feature] = features.get(feature, 0.0) + 1.0
            for alias_set in concept_token_sets(tag):
                for feature in alias_set - tag_features:
                    features[feature] = features.get(feature, 0.0) + 1.0
        return features

    def _make_vector(self, features: Mapping[str, float]) -> dict[str, float]:
        weighted = {
            feature: value * self._idf.get(feature, self._unknown_idf)
            for feature, value in features.items()
            if value > 0
        }
        norm = math.sqrt(sum(value * value for value in weighted.values()))
        if norm == 0:
            return {}
        return {feature: value / norm for feature, value in weighted.items()}

    def query_vector(self, interests: tuple[str, ...]) -> dict[str, float]:
        features: dict[str, float] = {}
        for interest in interests:
            # Keep the conservative metadata form and add matching aliases:
            # a French "médecine" query can retrieve an English "health"
            # category without flattening the catalog's own "santé" tags.
            search_interest = expand_interest(interest)
            query_features = set(phrase_features(canonical_concept(search_interest)))
            for alias_set in concept_token_sets(search_interest):
                query_features.update(alias_set)
            for feature in query_features:
                features[feature] = features.get(feature, 0.0) + 1.0
        return self._make_vector(features)

    @staticmethod
    def cosine(left: Mapping[str, float], right: Mapping[str, float]) -> float:
        if not left or not right:
            return 0.0
        if len(left) > len(right):
            left, right = right, left
        score = sum(value * right.get(feature, 0.0) for feature, value in left.items())
        return _clamp(score)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 6)


def _coerce_profile(
    visitor_profile: VisitorProfile | Mapping[str, Any],
) -> VisitorProfile:
    if isinstance(visitor_profile, VisitorProfile):
        return visitor_profile
    return VisitorProfile.from_mapping(visitor_profile)


def _coerce_options(
    options: RecommendationOptions | Mapping[str, Any] | None,
) -> RecommendationOptions:
    if options is None or isinstance(options, RecommendationOptions):
        return options or RecommendationOptions()
    return RecommendationOptions.from_mapping(options)


def _validate_catalog(
    catalog: Iterable[Exhibit | Mapping[str, Any]],
) -> tuple[Exhibit, ...]:
    if isinstance(catalog, (str, bytes)) or not isinstance(catalog, Iterable):
        raise ValueError("catalog must be an iterable of exhibit objects")
    exhibits: list[Exhibit] = []
    seen_ids: set[str] = set()
    for item in catalog:
        exhibit = item if isinstance(item, Exhibit) else Exhibit.from_mapping(item)
        if exhibit.exhibit_id in seen_ids:
            raise ValueError(f"duplicate exhibit_id: {exhibit.exhibit_id}")
        seen_ids.add(exhibit.exhibit_id)
        exhibits.append(exhibit)
    return tuple(exhibits)


def _matches_exclusion(exhibit: Exhibit, excluded_topic: str) -> bool:
    # Exclusions use the same FR/EN concept bridge as matching, so excluding
    # "health" also excludes a catalog tag "médecine" or "santé".
    # Whole-token matching avoids substring accidents: "art" does not exclude
    # an unrelated word such as "martien".
    fields = (exhibit.category, *exhibit.tags, exhibit.title, exhibit.description)
    return any(
        concept_tokens_present(field, excluded_topic) for field in fields
    )


def _structured_match(interest: str, value: str) -> float:
    interest_tokens = concept_token_sets(interest)
    value_tokens = concept_token_sets(value)
    if not interest_tokens or not value_tokens:
        return 0.0

    matched = sum(
        1
        for interest_concepts in interest_tokens
        if any(interest_concepts & value_concepts for value_concepts in value_tokens)
    )
    if matched == 0:
        return 0.0
    interest_coverage = matched / len(interest_tokens)
    if matched == len(interest_tokens) and len(interest_tokens) == len(value_tokens):
        return 1.0
    if matched == len(interest_tokens):
        return 0.85 * interest_coverage
    return 0.60 * interest_coverage


def _text_match(
    interest_tokens: tuple[frozenset[str], ...], value: str, full_score: float
) -> float:
    if not interest_tokens:
        return 0.0
    value_tokens = concept_token_sets(value)
    if not value_tokens:
        return 0.0
    matched = sum(
        1
        for interest_concepts in interest_tokens
        if any(interest_concepts & value_concepts for value_concepts in value_tokens)
    )
    if matched == 0:
        return 0.0
    coverage = matched / len(interest_tokens)
    if matched == len(interest_tokens):
        return full_score
    return full_score * coverage * 0.75


def _interest_details(
    profile: VisitorProfile, exhibit: Exhibit
) -> tuple[float, list[dict[str, Any]]]:
    """Compute one transparent best match per declared interest."""

    details: list[dict[str, Any]] = []
    raw_scores: list[float] = []
    for interest in profile.interests:
        search_interest = expand_interest(interest)
        interest_tokens = concept_token_sets(search_interest)
        best_score = 0.0
        best_field: str | None = None
        best_value: str | None = None

        structured_fields: list[tuple[str, str]] = [("category", exhibit.category)]
        structured_fields.extend(("tag", tag) for tag in exhibit.tags)
        if exhibit.tags:
            structured_fields.append(("tags", " ".join(exhibit.tags)))

        for field_name, value in structured_fields:
            score = _structured_match(search_interest, value)
            # A category is the exhibit's primary theme; a tag is a secondary
            # signal. Keeping this small distinction avoids a long list of
            # indistinguishable 1.0 scores while staying bounded and explicit.
            if field_name == "tag":
                score *= 0.95
            elif field_name == "tags":
                score *= 0.90
            if score > best_score:
                best_score, best_field, best_value = score, field_name, value

        # Titles can disambiguate a short metadata record. Descriptions are
        # deliberately excluded from scoring: a word such as "environment"
        # in an astronomy paragraph must not turn that exhibit into an ecology
        # recommendation. This also keeps the module away from document RAG.
        title_score = _text_match(interest_tokens, exhibit.title, full_score=0.45)
        if title_score > best_score:
            best_score, best_field, best_value = title_score, "title", exhibit.title

        raw_scores.append(best_score)
        detail = {
            "interest": interest,
            "score": _round(best_score),
            "matched_field": best_field,
            "matched_value": best_value,
        }
        if normalize_text(search_interest) != normalize_text(interest):
            detail["interpreted_as"] = search_interest
        details.append(detail)

    if not details:
        return 0.0, details
    # Use full-precision signals for scoring; rounded values are display-only.
    score = sum(raw_scores) / len(raw_scores)
    return _clamp(score), details


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _exhibit_similarity(left: Exhibit, right: Exhibit) -> float:
    """Theme similarity used only for MMR and novelty, never for routing."""

    tag_similarity = _jaccard(
        {canonical_concept(tag) for tag in left.tags},
        {canonical_concept(tag) for tag in right.tags},
    )
    category_similarity = float(
        canonical_concept(left.category) == canonical_concept(right.category)
    )
    return _clamp(0.8 * tag_similarity + 0.2 * category_similarity)


def _novelty(exhibit: Exhibit, visited_exhibits: tuple[Exhibit, ...]) -> float | None:
    if not visited_exhibits:
        return None
    similarity = max(_exhibit_similarity(exhibit, seen) for seen in visited_exhibits)
    return _clamp(1.0 - similarity)


def _depth_fit(
    exhibit: Exhibit, preferred_depth: str | None
) -> tuple[float | None, str | None]:
    canonical_preference = canonical_depth(preferred_depth)
    if canonical_preference is None or exhibit.depth_level is None:
        return None, canonical_preference
    distance = abs(DEPTH_VALUES[canonical_preference] - DEPTH_VALUES[exhibit.depth_level])
    return 1.0 - distance / 2.0, canonical_preference


def _reasons(
    exhibit: Exhibit,
    interest_details: list[dict[str, Any]],
    depth_fit: float | None,
    canonical_preference: str | None,
    novelty: float | None,
) -> tuple[str, ...]:
    reasons: list[str] = []
    positive_matches = [
        detail for detail in interest_details if float(detail["score"] or 0.0) > 0
    ]
    positive_matches.sort(
        key=lambda detail: (-float(detail["score"] or 0.0), str(detail["interest"]))
    )

    field_labels = {
        "category": "la catégorie",
        "tag": "le thème",
        "tags": "les thèmes de la fiche",
        "title": "le titre de la fiche",
        "description": "la description de la fiche",
    }
    for detail in positive_matches[:3]:
        score = float(detail["score"] or 0.0)
        interest = str(detail["interest"])
        field = str(detail["matched_field"])
        value = detail["matched_value"]
        label = field_labels.get(field, "les métadonnées de la fiche")
        if field in {"category", "tag"} and value:
            reasons.append(
                f"Proposée car vous avez choisi « {interest} » : "
                f"correspondance avec {label} « {value} »."
            )
        elif field == "tags":
            reasons.append(
                f"Proposée car vous avez choisi « {interest} » : "
                "correspondance avec les thèmes de la fiche."
            )
        elif score >= 0.2:
            reasons.append(
                f"Votre intérêt « {interest} » recoupe {label}."
            )

    if depth_fit is not None and canonical_preference is not None:
        if depth_fit == 1.0:
            reasons.append(
                f"Le niveau « {exhibit.depth_level} » correspond à votre préférence "
                f"« {canonical_preference} »."
            )
        elif depth_fit == 0.5:
            reasons.append(
                f"Le niveau « {exhibit.depth_level} » est proche de votre préférence "
                f"« {canonical_preference} »."
            )

    if novelty is not None and novelty >= 0.75:
        reasons.append(
            "Elle apporte des thèmes différents des expositions déjà vues "
            "pendant cette session."
        )

    if not reasons:
        reasons.append(
            "Correspondance limitée avec les métadonnées ; le score de pertinence "
            "doit être pris en compte avant présentation."
        )
    return tuple(reasons)


def _v2_candidate(
    exhibit: Exhibit,
    profile: VisitorProfile,
    visited_exhibits: tuple[Exhibit, ...],
) -> _Candidate:
    interest_score, interest_details = _interest_details(profile, exhibit)
    depth_fit, canonical_preference = _depth_fit(exhibit, profile.preferred_depth)
    novelty = _novelty(exhibit, visited_exhibits)

    weights = {"interest_match": INTEREST_WEIGHT}
    signals = {"interest_match": interest_score}
    if depth_fit is not None:
        weights["depth_fit"] = DEPTH_WEIGHT
        signals["depth_fit"] = depth_fit
    if novelty is not None:
        weights["novelty"] = NOVELTY_WEIGHT
        signals["novelty"] = novelty

    weight_sum = sum(weights.values())
    relevance = _clamp(
        sum(weights[name] * signals[name] for name in weights) / weight_sum
    )
    breakdown: dict[str, Any] = {
        "interest_match": _round(interest_score),
        "depth_fit": _round(depth_fit),
        "novelty": _round(novelty),
        "applied_weights": {name: _round(value) for name, value in weights.items()},
        "weight_sum": _round(weight_sum),
        "interest_matches": interest_details,
    }
    reasons = _reasons(
        exhibit,
        interest_details,
        depth_fit,
        canonical_preference,
        novelty,
    )
    return _Candidate(
        exhibit,
        relevance,
        breakdown,
        reasons,
        interest_score=interest_score,
    )


def _mmr_rerank(
    candidates: list[_Candidate], top_k: int, mmr_lambda: float
) -> list[_Candidate]:
    """Deterministic greedy MMR; relevance stays the calibrated raw score."""

    remaining = list(candidates)
    selected: list[_Candidate] = []
    max_redundancy = {candidate.exhibit.exhibit_id: 0.0 for candidate in remaining}

    while remaining and len(selected) < top_k:
        best_index = 0
        best_key: tuple[float, float] | None = None
        for index, candidate in enumerate(remaining):
            redundancy = max_redundancy[candidate.exhibit.exhibit_id]
            if not selected:
                mmr_score = candidate.relevance
            else:
                mmr_score = (
                    mmr_lambda * candidate.relevance
                    - (1.0 - mmr_lambda) * redundancy
                )
            # Strict improvement preserves the input catalog order for exact
            # ties. This is deterministic and lets curators control tie order.
            key = (mmr_score, candidate.relevance)
            if best_key is None or key > best_key:
                best_key = key
                best_index = index
                best_mmr_score = mmr_score
                best_redundancy = redundancy

        chosen = remaining.pop(best_index)
        selected.append(
            replace(
                chosen,
                mmr_score=best_mmr_score,
                max_similarity_to_previous=best_redundancy,
            )
        )
        # Each remaining item is compared once with the newly selected item;
        # keeping the running maximum avoids recomputing all previous pairs.
        for candidate in remaining:
            exhibit_id = candidate.exhibit.exhibit_id
            similarity = _exhibit_similarity(candidate.exhibit, chosen.exhibit)
            max_redundancy[exhibit_id] = max(
                max_redundancy[exhibit_id], similarity
            )
    return selected


def _reality_fields(exhibit: Exhibit) -> tuple[str, str]:
    if exhibit.reality_status == "fictional_future":
        return (
            "Projection fictive",
            f"Projection fictive ({exhibit.year}) : ce contenu ne décrit pas un fait historique.",
        )
    return (
        "Réalisation historique",
        f"Réalisation historique documentée ({exhibit.year}).",
    )


def _serialize(candidate: _Candidate, rank: int) -> dict[str, Any]:
    exhibit = candidate.exhibit
    reality_label, content_notice = _reality_fields(exhibit)
    breakdown = dict(candidate.breakdown)
    breakdown["mmr_score"] = _round(candidate.mmr_score)
    breakdown["max_similarity_to_previous"] = _round(
        candidate.max_similarity_to_previous
    )
    return {
        "rank": rank,
        "exhibit_id": exhibit.exhibit_id,
        "title": exhibit.title,
        "category": exhibit.category,
        "tags": list(exhibit.tags),
        "year": exhibit.year,
        "reality_status": exhibit.reality_status,
        "reality_label": reality_label,
        "content_notice": content_notice,
        "room_id": exhibit.room_id,
        "visit_duration": exhibit.visit_duration,
        "description": exhibit.description,
        "source": exhibit.source,
        "depth_level": exhibit.depth_level,
        "relevance_score": _round(candidate.relevance),
        # Alias used by the shared POST /api/visit-plan response contract.
        "score": _round(candidate.relevance),
        "score_breakdown": breakdown,
        "reasons": list(candidate.reasons),
        # The factual-status notice travels with every explanation, so a
        # future projection cannot be displayed as an unlabelled assertion.
        "explanation": " ".join((content_notice, *candidate.reasons)),
    }


def _empty_result(
    algorithm: str,
    status: str,
    warnings: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": status,
        "algorithm": algorithm,
        "recommendations": [],
        "explanations": [],
        "warnings": warnings,
        "metadata": metadata,
    }


def recommend(
    visitor_profile: VisitorProfile | Mapping[str, Any],
    catalog: Iterable[Exhibit | Mapping[str, Any]],
    options: RecommendationOptions | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Rank exhibits for one visitor without mutating or persisting any input.

    Parameters follow the team contract: ``(visitorProfile, catalog, options)``.
    ``time_budget`` is intentionally not used here: feasible route construction
    belongs to Mariem's module.
    """

    profile = _coerce_profile(visitor_profile)
    settings = _coerce_options(options)
    exhibits = _validate_catalog(catalog)
    warnings: list[dict[str, Any]] = []

    metadata: dict[str, Any] = {
        "catalog_size": len(exhibits),
        "top_k": settings.top_k,
        "only_historical": settings.only_historical,
        "min_relevance": settings.min_relevance,
        "mmr_lambda": settings.mmr_lambda,
        "min_interest_match": MIN_INTEREST_MATCH,
        "session_only": True,
        "filtered_counts": {
            "visited": 0,
            "excluded_topics": 0,
            "reality_status": 0,
            "below_relevance_threshold": 0,
        },
        "eligible_count": 0,
        "known_visited_count": 0,
    }

    if not exhibits:
        return _empty_result(
            settings.algorithm,
            "empty_catalog",
            [{"code": "empty_catalog", "message": "Le catalogue ne contient aucune fiche."}],
            metadata,
        )

    visited_ids = set(profile.visited_exhibits)
    known_visited = tuple(exhibit for exhibit in exhibits if exhibit.exhibit_id in visited_ids)
    unknown_visited = sorted(visited_ids - {exhibit.exhibit_id for exhibit in exhibits})
    if unknown_visited:
        warnings.append(
            {
                "code": "unknown_visited_exhibits",
                "message": "Certains identifiants d'expositions déjà vues sont absents du catalogue.",
                "exhibit_ids": unknown_visited,
            }
        )

    eligible: list[Exhibit] = []
    for exhibit in exhibits:
        if exhibit.exhibit_id in visited_ids:
            metadata["filtered_counts"]["visited"] += 1
            continue
        if any(
            _matches_exclusion(exhibit, excluded_topic)
            for excluded_topic in profile.excluded_topics
        ):
            metadata["filtered_counts"]["excluded_topics"] += 1
            continue
        if settings.only_historical and exhibit.reality_status != "historical":
            metadata["filtered_counts"]["reality_status"] += 1
            continue
        eligible.append(exhibit)

    metadata["eligible_count"] = len(eligible)
    metadata["known_visited_count"] = len(known_visited)

    if not profile.interests:
        warnings.append(
            {
                "code": "no_interests",
                "message": "Aucun centre d'intérêt n'a été fourni pour cette session.",
            }
        )
        return _empty_result(settings.algorithm, "no_interests", warnings, metadata)

    canonical_preference = canonical_depth(profile.preferred_depth)
    if profile.preferred_depth and canonical_preference is None:
        warnings.append(
            {
                "code": "unknown_preferred_depth",
                "message": (
                    f"Niveau de détail non reconnu : {profile.preferred_depth!r}. "
                    "Ce signal n'a pas été utilisé."
                ),
            }
        )

    if not eligible:
        warnings.append(
            {
                "code": "no_eligible_exhibits",
                "message": "Aucune fiche ne reste après les filtres stricts.",
            }
        )
        return _empty_result(
            settings.algorithm, "no_relevant_exhibits", warnings, metadata
        )

    candidates: list[_Candidate] = []
    if settings.algorithm == "v1_baseline":
        index = _MetadataTfidfIndex(exhibits)
        query_vector = index.query_vector(profile.interests)
        exhibit_positions = {
            exhibit.exhibit_id: position for position, exhibit in enumerate(exhibits)
        }
        for exhibit in eligible:
            exhibit_index = exhibit_positions[exhibit.exhibit_id]
            score = index.cosine(query_vector, index._document_vectors[exhibit_index])
            if score <= 0:
                metadata["filtered_counts"]["below_relevance_threshold"] += 1
                continue
            if score < settings.min_relevance:
                metadata["filtered_counts"]["below_relevance_threshold"] += 1
                continue
            interest_score, interest_details = _interest_details(profile, exhibit)
            shared_features = sorted(
                set(query_vector) & set(index._document_vectors[exhibit_index])
            )
            breakdown = {
                "tfidf_cosine": _round(score),
                "interest_match": _round(interest_score),
                "interest_matches": interest_details,
                "shared_metadata_features": [
                    feature.replace("_", " ") for feature in shared_features
                ],
            }
            reasons = _reasons(
                exhibit,
                interest_details,
                depth_fit=None,
                canonical_preference=None,
                novelty=None,
            )
            candidates.append(
                _Candidate(
                    exhibit,
                    score,
                    breakdown,
                    reasons,
                    interest_score=interest_score,
                )
            )
        # Python's stable sort preserves catalog order for exact ties.
        candidates.sort(key=lambda candidate: -candidate.relevance)
        selected = candidates[: settings.top_k]
    else:
        for exhibit in eligible:
            candidate = _v2_candidate(exhibit, profile, known_visited)
            if (
                candidate.interest_score < MIN_INTEREST_MATCH
                or candidate.relevance < settings.min_relevance
            ):
                metadata["filtered_counts"]["below_relevance_threshold"] += 1
                continue
            candidates.append(candidate)
        selected = _mmr_rerank(candidates, settings.top_k, settings.mmr_lambda)

    if not selected:
        warnings.append(
            {
                "code": "no_relevant_exhibits",
                "message": (
                    "Aucune fiche n'atteint le seuil de pertinence pour ces intérêts."
                ),
            }
        )
        return _empty_result(
            settings.algorithm, "no_relevant_exhibits", warnings, metadata
        )

    recommendations = [
        _serialize(candidate, rank) for rank, candidate in enumerate(selected, start=1)
    ]
    metadata["returned_count"] = len(recommendations)
    metadata["best_relevance_score"] = max(
        recommendation["relevance_score"] for recommendation in recommendations
    )
    return {
        "status": "ok",
        "algorithm": settings.algorithm,
        "recommendations": recommendations,
        "explanations": [
            recommendation["explanation"] for recommendation in recommendations
        ],
        "warnings": warnings,
        "metadata": metadata,
    }


def recommend_baseline(
    visitor_profile: VisitorProfile | Mapping[str, Any],
    catalog: Iterable[Exhibit | Mapping[str, Any]],
    options: RecommendationOptions | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Convenience wrapper forcing ``v1_baseline``."""

    if isinstance(options, RecommendationOptions):
        settings: RecommendationOptions | Mapping[str, Any] = replace(
            options, algorithm="v1_baseline"
        )
    else:
        settings = dict(options or {})
        settings["algorithm"] = "v1_baseline"
    return recommend(visitor_profile, catalog, settings)


def recommend_diversified(
    visitor_profile: VisitorProfile | Mapping[str, Any],
    catalog: Iterable[Exhibit | Mapping[str, Any]],
    options: RecommendationOptions | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Convenience wrapper forcing ``v2_diversified``."""

    if isinstance(options, RecommendationOptions):
        settings: RecommendationOptions | Mapping[str, Any] = replace(
            options, algorithm="v2_diversified"
        )
    else:
        settings = dict(options or {})
        settings["algorithm"] = "v2_diversified"
    return recommend(visitor_profile, catalog, settings)
