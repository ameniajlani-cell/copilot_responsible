"""Validated data contracts for Ameni's recommendation module."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .text import canonical_depth, unique_normalized

REALITY_STATUSES = frozenset({"historical", "fictional_future"})
ALGORITHMS = frozenset({"v1_baseline", "v2_diversified"})


def _mapping_value(data: Mapping[str, Any], snake_name: str, camel_name: str) -> Any:
    if snake_name in data:
        return data[snake_name]
    return data.get(camel_name)


def _string_tuple(
    value: Any,
    field_name: str,
    *,
    max_items: int | None = None,
    max_item_length: int | None = None,
) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str) or not isinstance(value, (list, tuple)):
        raise ValueError(f"{field_name} must be a list of strings")
    if max_items is not None and len(value) > max_items:
        raise ValueError(f"{field_name} accepts at most {max_items} entries")
    if any(not isinstance(item, str) for item in value):
        raise ValueError(f"{field_name} must contain only strings")
    if max_item_length is not None and any(
        len(item) > max_item_length for item in value
    ):
        raise ValueError(
            f"{field_name} entries must be at most {max_item_length} characters"
        )
    return unique_normalized(value)


def _finite_number(value: Any, field_name: str, *, strictly_positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be finite")
    if strictly_positive and number <= 0:
        raise ValueError(f"{field_name} must be greater than zero")
    if not strictly_positive and number < 0:
        raise ValueError(f"{field_name} must be greater than or equal to zero")
    return number


@dataclass(frozen=True, slots=True)
class Exhibit:
    """One catalog item, following the team's shared exhibit contract."""

    exhibit_id: str
    title: str
    category: str
    tags: tuple[str, ...]
    year: int
    reality_status: str
    room_id: str
    visit_duration: float
    description: str
    source: str
    depth_level: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("exhibit_id", "title", "category", "room_id", "description", "source"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        object.__setattr__(self, "tags", _string_tuple(self.tags, "tags"))
        if isinstance(self.year, bool) or not isinstance(self.year, int):
            raise ValueError("year must be an integer")
        if self.reality_status not in REALITY_STATUSES:
            raise ValueError(
                f"reality_status must be one of {sorted(REALITY_STATUSES)}"
            )
        if self.reality_status == "historical" and not 2006 <= self.year <= 2026:
            raise ValueError("a historical exhibit must have a year in 2006..2026")
        if self.reality_status == "fictional_future" and not 2027 <= self.year <= 2046:
            raise ValueError("a fictional_future exhibit must have a year in 2027..2046")
        object.__setattr__(
            self,
            "visit_duration",
            _finite_number(self.visit_duration, "visit_duration", strictly_positive=True),
        )
        if self.depth_level is not None:
            if not isinstance(self.depth_level, str):
                raise ValueError("depth_level must be a string or null")
            if not self.depth_level.strip():
                object.__setattr__(self, "depth_level", None)
            else:
                depth = canonical_depth(self.depth_level)
                if depth is None:
                    raise ValueError(f"unknown depth_level: {self.depth_level!r}")
                object.__setattr__(self, "depth_level", depth)

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> Exhibit:
        if not isinstance(data, Mapping):
            raise ValueError("each catalog item must be an object")
        if "tags" not in data:
            raise ValueError("tags is required (use an empty list when appropriate)")
        return cls(
            exhibit_id=data.get("exhibit_id", data.get("exhibitId")),
            title=data.get("title"),
            category=data.get("category"),
            tags=data.get("tags"),
            year=data.get("year"),
            reality_status=_mapping_value(data, "reality_status", "realityStatus"),
            room_id=_mapping_value(data, "room_id", "roomId"),
            visit_duration=_mapping_value(data, "visit_duration", "visitDuration"),
            description=data.get("description"),
            source=data.get("source"),
            depth_level=_mapping_value(data, "depth_level", "depthLevel"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "exhibit_id": self.exhibit_id,
            "title": self.title,
            "category": self.category,
            "tags": list(self.tags),
            "year": self.year,
            "reality_status": self.reality_status,
            "room_id": self.room_id,
            "visit_duration": self.visit_duration,
            "description": self.description,
            "source": self.source,
            "depth_level": self.depth_level,
        }


@dataclass(frozen=True, slots=True)
class VisitorProfile:
    """Temporary, session-only visitor preferences; never persisted by the engine."""

    interests: tuple[str, ...] = ()
    excluded_topics: tuple[str, ...] = ()
    preferred_depth: str | None = None
    time_budget: float | None = None
    visited_exhibits: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "interests",
            _string_tuple(
                self.interests,
                "interests",
                max_items=20,
                max_item_length=80,
            ),
        )
        object.__setattr__(
            self,
            "excluded_topics",
            _string_tuple(
                self.excluded_topics,
                "excluded_topics",
                max_items=20,
                max_item_length=80,
            ),
        )
        object.__setattr__(
            self,
            "visited_exhibits",
            _string_tuple(self.visited_exhibits, "visited_exhibits"),
        )
        if self.preferred_depth is not None and not isinstance(self.preferred_depth, str):
            raise ValueError("preferred_depth must be a string or null")
        if self.time_budget is not None:
            if (
                isinstance(self.time_budget, bool)
                or not isinstance(self.time_budget, int)
                or not 1 <= self.time_budget <= 600
            ):
                raise ValueError(
                    "time_budget_minutes must be an integer between 1 and 600"
                )

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> VisitorProfile:
        if not isinstance(data, Mapping):
            raise ValueError("visitor_profile must be an object")
        time_budget = data.get("time_budget")
        if time_budget is None:
            time_budget = data.get("time_budget_minutes")
        if time_budget is None:
            time_budget = data.get("timeBudgetMinutes")
        if time_budget is None:
            time_budget = data.get("timeBudget")
        return cls(
            interests=data.get("interests", ()),
            excluded_topics=_mapping_value(data, "excluded_topics", "excludedTopics") or (),
            preferred_depth=_mapping_value(data, "preferred_depth", "preferredDepth"),
            time_budget=time_budget,
            visited_exhibits=_mapping_value(data, "visited_exhibits", "visitedExhibits") or (),
        )


@dataclass(frozen=True, slots=True)
class RecommendationOptions:
    """Configuration that does not contain visitor data."""

    algorithm: str = "v2_diversified"
    top_k: int = 5
    only_historical: bool = False
    min_relevance: float = 0.15
    mmr_lambda: float = 0.80

    def __post_init__(self) -> None:
        if self.algorithm not in ALGORITHMS:
            raise ValueError(f"algorithm must be one of {sorted(ALGORITHMS)}")
        if isinstance(self.top_k, bool) or not isinstance(self.top_k, int) or self.top_k < 1:
            raise ValueError("top_k must be an integer greater than or equal to one")
        if not isinstance(self.only_historical, bool):
            raise ValueError("only_historical must be a boolean")
        for field_name in ("min_relevance", "mmr_lambda"):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{field_name} must be a number in [0, 1]")
            if not math.isfinite(float(value)) or not 0 <= float(value) <= 1:
                raise ValueError(f"{field_name} must be a number in [0, 1]")
            object.__setattr__(self, field_name, float(value))

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> RecommendationOptions:
        if data is None:
            return cls()
        if not isinstance(data, Mapping):
            raise ValueError("options must be an object")
        return cls(
            algorithm=data.get("algorithm", "v2_diversified"),
            top_k=_mapping_value(data, "top_k", "topK")
            if _mapping_value(data, "top_k", "topK") is not None
            else 5,
            only_historical=_mapping_value(data, "only_historical", "onlyHistorical")
            if _mapping_value(data, "only_historical", "onlyHistorical") is not None
            else False,
            min_relevance=_mapping_value(data, "min_relevance", "minRelevance")
            if _mapping_value(data, "min_relevance", "minRelevance") is not None
            else 0.15,
            mmr_lambda=_mapping_value(data, "mmr_lambda", "mmrLambda")
            if _mapping_value(data, "mmr_lambda", "mmrLambda") is not None
            else 0.80,
        )
