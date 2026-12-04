"""Ranking and diversity metrics used by the reproducible evaluation script."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .models import Exhibit
from .text import normalize_text


def _validate_k(k: int) -> None:
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")


def precision_at_k(
    recommended_ids: Sequence[str], relevant_ids: Iterable[str], k: int
) -> float:
    """Precision@k with denominator k (missing recommendations count as misses)."""

    _validate_k(k)
    relevant = set(relevant_ids)
    hits = sum(exhibit_id in relevant for exhibit_id in recommended_ids[:k])
    return hits / k


def recall_at_k(
    recommended_ids: Sequence[str], relevant_ids: Iterable[str], k: int
) -> float | None:
    """Recall@k, or None when a profile has no annotated relevant item."""

    _validate_k(k)
    relevant = set(relevant_ids)
    if not relevant:
        return None
    hits = sum(exhibit_id in relevant for exhibit_id in recommended_ids[:k])
    return hits / len(relevant)


def ndcg_at_k(
    recommended_ids: Sequence[str], judgments: Mapping[str, int], k: int
) -> float | None:
    """NDCG@k with exponential gains; unjudged exhibits receive grade zero."""

    _validate_k(k)
    if any(
        isinstance(grade, bool) or not isinstance(grade, int) or grade < 0
        for grade in judgments.values()
    ):
        raise ValueError("NDCG judgments must be non-negative integers")
    ideal_grades = sorted(judgments.values(), reverse=True)[:k]
    ideal_dcg = sum(
        (2**grade - 1) / math.log2(rank + 1)
        for rank, grade in enumerate(ideal_grades, start=1)
    )
    if ideal_dcg == 0:
        return None
    dcg = sum(
        (2 ** judgments.get(exhibit_id, 0) - 1) / math.log2(rank + 1)
        for rank, exhibit_id in enumerate(recommended_ids[:k], start=1)
    )
    return dcg / ideal_dcg


def _tag_set(item: Exhibit | Mapping[str, Any]) -> set[str]:
    tags = item.tags if isinstance(item, Exhibit) else item.get("tags", ())
    return {normalize_text(tag) for tag in tags if normalize_text(tag)}


def intra_list_diversity(items: Sequence[Exhibit | Mapping[str, Any]]) -> float:
    """Mean pairwise Jaccard distance between tag sets (0 for lists under two)."""

    if len(items) < 2:
        return 0.0
    tag_sets = [_tag_set(item) for item in items]
    distances: list[float] = []
    for index, left in enumerate(tag_sets):
        for right in tag_sets[index + 1 :]:
            union = left | right
            similarity = len(left & right) / len(union) if union else 1.0
            distances.append(1.0 - similarity)
    return sum(distances) / len(distances)


def catalog_coverage(
    recommendation_lists: Iterable[Sequence[str]], catalog_size: int
) -> float:
    """Fraction of the full catalog recommended at least once."""

    if isinstance(catalog_size, bool) or not isinstance(catalog_size, int) or catalog_size < 1:
        raise ValueError("catalog_size must be a positive integer")
    distinct = {exhibit_id for recommendations in recommendation_lists for exhibit_id in recommendations}
    return len(distinct) / catalog_size


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0
