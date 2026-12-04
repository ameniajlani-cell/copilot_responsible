"""Adapters between Ameni's internal output and Malak's public API contract.

Ameni's engine intentionally keeps its own detailed/internal status values.
The public ``POST /api/visit-plan`` response is assembled by the backend with
Malak's decision and Mariem's itinerary. These helpers make that boundary
explicit instead of leaking internal fields such as ``relevance_score`` or
warning objects into the UI contract.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from .models import VisitorProfile

API_STATUSES = frozenset(
    {"success", "partial", "needs_clarification", "refused", "unavailable"}
)
API_DEPTHS = frozenset({"beginner", "standard", "detailed"})


class ApiContractError(ValueError):
    """Request validation error that the backend can turn into HTTP 422."""

    def __init__(self, errors: Mapping[str, str]) -> None:
        self.errors = dict(errors)
        super().__init__(
            "; ".join(f"{field}: {message}" for field, message in self.errors.items())
        )


def _string_list(
    payload: Mapping[str, Any],
    field: str,
    errors: dict[str, str],
    *,
    max_items: int | None = None,
    max_item_length: int | None = None,
) -> tuple[str, ...]:
    if field not in payload:
        return ()
    value = payload[field]
    if not isinstance(value, (list, tuple)) or isinstance(value, (str, bytes)):
        errors[field] = "must be an array of strings"
        return ()
    if max_items is not None and len(value) > max_items:
        errors[field] = f"accepts at most {max_items} entries"
    valid: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            errors[f"{field}[{index}]"] = "must be a string"
            continue
        if max_item_length is not None and len(item) > max_item_length:
            errors[f"{field}[{index}]"] = (
                f"must be at most {max_item_length} characters"
            )
            continue
        valid.append(item)
    return tuple(valid)


def profile_from_api_request(payload: Mapping[str, Any]) -> VisitorProfile:
    """Validate a public request and map it to Ameni's temporary profile.

    ``text`` is checked only for the public size limit; its safety meaning is
    Malak's responsibility. It is deliberately not stored in VisitorProfile.
    """

    if not isinstance(payload, Mapping):
        raise ApiContractError({"body": "must be a JSON object"})

    errors: dict[str, str] = {}
    time_budget = payload.get("time_budget_minutes")
    if "time_budget_minutes" not in payload:
        errors["time_budget_minutes"] = "is required"
    elif (
        isinstance(time_budget, bool)
        or not isinstance(time_budget, int)
        or not 1 <= time_budget <= 600
    ):
        errors["time_budget_minutes"] = "must be an integer between 1 and 600"

    interests = _string_list(
        payload,
        "interests",
        errors,
        max_items=20,
        max_item_length=80,
    )
    excluded_topics = _string_list(
        payload,
        "excluded_topics",
        errors,
        max_items=20,
        max_item_length=80,
    )
    # The public contract does not impose a count/length limit on catalog IDs.
    visited_exhibits = _string_list(payload, "visited_exhibits", errors)

    preferred_depth = payload.get("preferred_depth", "standard")
    if (
        not isinstance(preferred_depth, str)
        or preferred_depth not in API_DEPTHS
    ):
        errors["preferred_depth"] = "must be beginner, standard or detailed"

    if "text" in payload:
        text = payload["text"]
        if not isinstance(text, str):
            errors["text"] = "must be a string"
        elif len(text) > 500:
            errors["text"] = "must be at most 500 characters"

    if errors:
        raise ApiContractError(errors)

    return VisitorProfile(
        interests=interests,
        excluded_topics=excluded_topics,
        preferred_depth=preferred_depth,
        time_budget=time_budget,
        visited_exhibits=visited_exhibits,
    )


def _engine_warning_texts(result: Mapping[str, Any] | None) -> list[str]:
    if not result:
        return []
    texts: list[str] = []
    for warning in result.get("warnings", []):
        if isinstance(warning, str):
            texts.append(warning)
        elif isinstance(warning, Mapping):
            message = warning.get("message")
            if isinstance(message, str):
                texts.append(message)
    return texts


def to_recommendation_payload(
    result: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    """Map recommendations to exactly the public recommendation fields."""

    if not result:
        return []
    payload: list[dict[str, Any]] = []
    for recommendation in result.get("recommendations", []):
        payload.append(
            {
                "exhibit_id": recommendation["exhibit_id"],
                "rank": recommendation["rank"],
                "explanation": recommendation["explanation"],
                "title": recommendation["title"],
                "category": recommendation["category"],
                "reality_status": recommendation["reality_status"],
                "year": recommendation["year"],
                "score": recommendation.get(
                    "score", recommendation.get("relevance_score", 0.0)
                ),
            }
        )
    return payload


def _infer_api_status(
    result: Mapping[str, Any] | None, itinerary: list[dict[str, Any]]
) -> str:
    if not result:
        return "unavailable"
    internal_status = result.get("status")
    if internal_status == "ok":
        return "success" if itinerary else "partial"
    if internal_status == "no_interests":
        return "needs_clarification"
    if internal_status == "no_relevant_exhibits":
        return "partial"
    if internal_status == "empty_catalog":
        return "unavailable"
    if internal_status in API_STATUSES:
        return str(internal_status)
    return "unavailable"


def to_visit_plan_response(
    result: Mapping[str, Any] | None,
    *,
    status: str | None = None,
    message: str = "",
    itinerary: Iterable[Mapping[str, Any]] | None = None,
    total_duration_minutes: int | float | None = None,
    time_budget_minutes: int | None = None,
    warnings: Iterable[str] = (),
    explanations: Iterable[str] = (),
) -> dict[str, Any]:
    """Build the complete public response with Malak/Mariem's contributions.

    Ameni does not invent an itinerary or a safety decision. Callers should pass
    Malak's final ``status``/``message`` and Mariem's ``itinerary`` and total.
    If status is omitted, a conservative mapping is used for prototyping.
    """

    if time_budget_minutes is not None and (
        isinstance(time_budget_minutes, bool)
        or not isinstance(time_budget_minutes, int)
        or not 1 <= time_budget_minutes <= 600
    ):
        raise ValueError("time_budget_minutes must be an integer between 1 and 600")
    if isinstance(warnings, (str, bytes)) or isinstance(explanations, (str, bytes)):
        raise ValueError("warnings and explanations must be iterables of strings")
    warning_extras = tuple(warnings)
    explanation_extras = tuple(explanations)
    if any(not isinstance(text, str) for text in warning_extras):
        raise ValueError("warnings must contain only strings")
    if any(not isinstance(text, str) for text in explanation_extras):
        raise ValueError("explanations must contain only strings")

    if isinstance(itinerary, Mapping) or isinstance(itinerary, (str, bytes)):
        raise ValueError("itinerary must be an iterable of objects")
    itinerary_list = [dict(item) for item in (itinerary or ())]
    required_itinerary_fields = {
        "exhibit_id",
        "order",
        "room_id",
        "visit_duration",
        "title",
    }
    for index, item in enumerate(itinerary_list, start=1):
        missing = required_itinerary_fields - set(item)
        if missing:
            raise ValueError(
                f"itinerary[{index - 1}] is missing fields: {sorted(missing)}"
            )
        if (
            not isinstance(item["exhibit_id"], str)
            or not isinstance(item["room_id"], str)
            or not isinstance(item["title"], str)
        ):
            raise ValueError("itinerary identifiers, room_id and title must be strings")
        if (
            isinstance(item["order"], bool)
            or not isinstance(item["order"], int)
            or item["order"] != index
        ):
            raise ValueError("itinerary order values must be sequential from 1")
        if (
            isinstance(item["visit_duration"], bool)
            or not isinstance(item["visit_duration"], (int, float))
            or not math.isfinite(float(item["visit_duration"]))
            or item["visit_duration"] <= 0
        ):
            raise ValueError("itinerary visit_duration must be a positive number")
    api_status = status or _infer_api_status(result, itinerary_list)
    if not isinstance(api_status, str) or api_status not in API_STATUSES:
        raise ValueError(f"status must be one of {sorted(API_STATUSES)}")
    if not isinstance(message, str):
        raise ValueError("message must be a string")

    if total_duration_minutes is None:
        if itinerary_list:
            raise ValueError(
                "total_duration_minutes is required when an itinerary is provided"
            )
        total_duration = 0
    else:
        if isinstance(total_duration_minutes, bool) or not isinstance(
            total_duration_minutes, (int, float)
        ):
            raise ValueError("total_duration_minutes must be a number")
        if not math.isfinite(float(total_duration_minutes)):
            raise ValueError("total_duration_minutes must be finite")
        if total_duration_minutes < 0:
            raise ValueError("total_duration_minutes cannot be negative")
        if itinerary_list and time_budget_minutes is None:
            raise ValueError(
                "time_budget_minutes is required to validate an itinerary"
            )
        if (
            time_budget_minutes is not None
            and total_duration_minutes > time_budget_minutes
        ):
            raise ValueError("total_duration_minutes cannot exceed the time budget")
        if not itinerary_list and total_duration_minutes != 0:
            raise ValueError("an empty itinerary must have a zero total duration")
        visit_time = sum(item["visit_duration"] for item in itinerary_list)
        if total_duration_minutes < visit_time:
            raise ValueError(
                "total_duration_minutes cannot be shorter than the visits"
            )
        total_duration = total_duration_minutes

    recommendations = to_recommendation_payload(result)
    blocked_status = api_status in {
        "refused",
        "needs_clarification",
        "unavailable",
    }
    if blocked_status:
        recommendations = []
        itinerary_list = []
        total_duration = 0
    future_warnings = [
        f"Fiche {item['exhibit_id']} : projection fictive, à présenter comme "
        "prospective, pas comme un fait."
        for item in recommendations
        if item["reality_status"] == "fictional_future"
    ]
    all_warnings = [
        *_engine_warning_texts(result),
        *future_warnings,
        *warning_extras,
    ]
    # Keep one explanation per recommendation (and planner-added messages):
    # identical strings can legitimately belong to different exhibits.
    all_explanations = [
        *((result or {}).get("explanations", [])),
        *explanation_extras,
    ]
    if blocked_status:
        all_explanations = []
    if api_status in {"refused", "needs_clarification"}:
        all_warnings = []
    if api_status == "success" and (not recommendations or not itinerary_list):
        raise ValueError("success requires recommendations and a complete itinerary")

    if api_status == "success":
        public_message = ""
    elif message:
        public_message = message
    elif api_status == "needs_clarification":
        public_message = "Pouvez-vous préciser vos centres d’intérêt ?"
    elif api_status == "unavailable":
        public_message = "Le service de recommandation est momentanément indisponible."
    elif api_status == "refused":
        public_message = "Cette demande ne peut pas être traitée."
    else:
        # ``partial`` may legitimately have an empty message; the detailed
        # warnings/explanations carry the displayable information.
        public_message = ""

    return {
        "status": api_status,
        "message": public_message,
        "recommendations": recommendations,
        "itinerary": itinerary_list,
        "total_duration_minutes": total_duration,
        "warnings": all_warnings,
        "explanations": all_explanations,
    }


def unavailable_response(message: str) -> dict[str, Any]:
    """Convenience response for a recommender/catalog contract failure."""

    return to_visit_plan_response(None, status="unavailable", message=message)
