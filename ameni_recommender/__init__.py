"""Public API for Ameni's exhibit recommendation module."""

from .engine import recommend, recommend_baseline, recommend_diversified
from .models import Exhibit, RecommendationOptions, VisitorProfile

__all__ = [
    "Exhibit",
    "RecommendationOptions",
    "VisitorProfile",
    "recommend",
    "recommend_baseline",
    "recommend_diversified",
]

__version__ = "1.0.0"
