
import re
from .request_classifier import normalize

# Controlled vocabulary: normalized visitor expressions -> catalogue tags.
INTEREST_KEYWORDS = {
    "espace": ["espace", "spatial", "spatiale", "spatiaux", "astronomie"],
    "innovation": ["innovation", "innovations", "innovant", "innovante"],
    "science": ["science", "sciences", "scientifique", "scientifiques"],
    "technologie": ["technologie", "technologies", "technologique"],
    "medecine": ["medecine", "medical", "medicaux", "sante", "vaccin", "vaccins"],
    "environnement": ["environnement", "ecologie", "ecologique", "climat"],
    "energie": ["energie", "energies", "solaire", "electricite"],
    "societe": ["societe", "social", "sociaux", "population"],
    "futur": ["futur", "future", "avenir", "prospective"],
}

def extract_interests(text):
    """Extract only recognized catalogue tags from visitor text."""
    normalized = normalize(text)
    found = []

    for tag, keywords in INTEREST_KEYWORDS.items():
        for keyword in keywords:
            pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
            if re.search(pattern, normalized):
                found.append(tag)
                break

    return found
