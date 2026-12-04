"""Integration helpers for Malak's ``backend.adapters.recommend`` contract.

The backend owns the public HTTP response and the authoritative catalog. This
module only adapts Ameni's internal result to the small list-of-dictionaries
shape documented at the top of ``backend/adapters.py``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .engine import recommend


def recommend_for_backend(
    profile: Mapping[str, Any],
    catalog: Iterable[Mapping[str, Any]],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Return Ameni's candidates in the backend adapter's expected shape.

    ``catalog`` must be the backend's already validated catalog records, so
    exhibit IDs always agree with Malak's and Mariem's modules. Invalid catalog
    records are allowed to raise: the backend treats that as a module failure
    and returns ``unavailable`` rather than a false empty success.
    """

    result = recommend(
        profile,
        catalog,
        {
            "algorithm": "v2_diversified",
            "top_k": top_k,
        },
    )
    if result.get("status") != "ok":
        return []

    return [
        {
            "exhibit_id": item["exhibit_id"],
            "rank": item["rank"],
            "score": item["relevance_score"],
            "reason": item["explanation"],
        }
        for item in result["recommendations"]
    ]
