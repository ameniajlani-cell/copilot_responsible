"""Public API for Ameni's exhibit recommendation module."""

from .api_contract import (
    ApiContractError,
    profile_from_api_request,
    to_recommendation_payload,
    to_visit_plan_response,
    unavailable_response,
)
from .engine import recommend, recommend_baseline, recommend_diversified
from .integration import recommend_for_backend
from .models import Exhibit, RecommendationOptions, VisitorProfile

__all__ = [
    "ApiContractError",
    "Exhibit",
    "RecommendationOptions",
    "VisitorProfile",
    "profile_from_api_request",
    "recommend",
    "recommend_baseline",
    "recommend_diversified",
    "recommend_for_backend",
    "to_recommendation_payload",
    "to_visit_plan_response",
    "unavailable_response",
]

__version__ = "1.2.0"
