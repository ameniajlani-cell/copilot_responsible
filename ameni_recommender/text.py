"""Small, deterministic text helpers used by the recommender.

No language model, network call, or hidden state is involved.  Normalisation is
intentionally conservative: case, accents, punctuation and French stop words
are handled, but no aggressive stemming is performed.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from itertools import pairwise

_STOP_WORDS = frozenset(
    {
        "a",
        "au",
        "aux",
        "avec",
        "ce",
        "ces",
        "cet",
        "cette",
        "d",
        "dans",
        "de",
        "des",
        "du",
        "en",
        "et",
        "la",
        "le",
        "les",
        "leur",
        "leurs",
        "ou",
        "par",
        "pour",
        "sur",
        "un",
        "une",
        "à",
    }
)

_DEPTH_ALIASES = {
    "decouverte": "decouverte",
    "debutant": "decouverte",
    "general": "decouverte",
    "vulgarisation": "decouverte",
    "simple": "decouverte",
    "facile": "decouverte",
    "introductif": "decouverte",
    "introductive": "decouverte",
    "beginner": "decouverte",
    "general public": "decouverte",
    "intermediaire": "intermediaire",
    "moyen": "intermediaire",
    "moyenne": "intermediaire",
    "standard": "intermediaire",
    "intermediate": "intermediaire",
    "approfondi": "approfondi",
    "approfondie": "approfondi",
    "avance": "approfondi",
    "avancee": "approfondi",
    "expert": "approfondi",
    "detaille": "approfondi",
    "detaillee": "approfondi",
    "advanced": "approfondi",
}

DEPTH_VALUES = {"decouverte": 0, "intermediaire": 1, "approfondi": 2}



# Small, explicit vocabulary bridge for frequent visitor wording. This is not
# an embedding model or a hidden ontology; every mapping is auditable here.
_INTEREST_ALIASES = {
    "maladie": "medecine",
    "maladies": "medecine",
    "disease": "medecine",
    "diseases": "medecine",
    "health": "sante",
    "medicine": "medecine",
    "environment": "environnement",
    "ecologie": "environnement",
    "space": "espace",
    "climate": "climat",
    "ai": "intelligence artificielle",
    "ia": "intelligence artificielle",
    "accessibility": "accessibilite",
}

def normalize_text(value: str) -> str:
    """Return a lower-case, accent-free comparison form."""

    value = value.replace("œ", "oe").replace("Œ", "OE")
    value = value.replace("æ", "ae").replace("Æ", "AE")
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(without_accents.casefold().split())


def tokenize(value: str, *, remove_stop_words: bool = True) -> tuple[str, ...]:
    """Tokenize normalized text without applying lossy stemming."""

    normalized = normalize_text(value)
    raw_tokens = re.findall(r"[a-z0-9]+", normalized)
    if not remove_stop_words:
        return tuple(raw_tokens)
    return tuple(token for token in raw_tokens if token not in _STOP_WORDS)


def unique_normalized(values: Iterable[str]) -> tuple[str, ...]:
    """Deduplicate strings by normalized form while preserving display order."""

    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = " ".join(value.split())
        key = normalize_text(cleaned)
        if cleaned and key and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return tuple(result)


def phrase_features(value: str) -> tuple[str, ...]:
    """Build unigram/bigram features for the metadata-only TF-IDF baseline."""

    tokens = tokenize(value)
    if not tokens:
        return ()
    features = list(tokens)
    features.extend(
        f"{left}_{right}" for left, right in pairwise(tokens)
    )
    return tuple(features)


def contains_token_phrase(container: Iterable[str], phrase: Iterable[str]) -> bool:
    """Whether *phrase* occurs contiguously in *container*."""

    container_tuple = tuple(container)
    phrase_tuple = tuple(phrase)
    if not phrase_tuple or len(phrase_tuple) > len(container_tuple):
        return False
    width = len(phrase_tuple)
    return any(
        container_tuple[start : start + width] == phrase_tuple
        for start in range(len(container_tuple) - width + 1)
    )


def canonical_depth(value: str | None) -> str | None:
    """Map common French/English depth labels to three ordered levels."""

    if value is None:
        return None
    normalized = normalize_text(value)
    if not normalized:
        return None
    return _DEPTH_ALIASES.get(normalized)


def expand_interest(value: str) -> str:
    """Map a small set of common FR/EN interest aliases transparently."""

    normalized = normalize_text(value)
    return _INTEREST_ALIASES.get(normalized, value)
