"""Optional NLP step: find extra keyword candidates in a JD with spaCy.

Dictionary skills are exact and reliable. This step finds OTHER important
phrases (domain terms, tools missing from the dictionary). The output is a
list of unverified candidates, not facts. If spaCy or its model is not
installed, this returns None and the rest of the app keeps working.
"""

import logging
from collections import Counter
from functools import lru_cache

logger = logging.getLogger("jobready.nlp")

MODEL_NAME = "en_core_web_sm"
MAX_CHARS = 20000

# Words that appear in every job ad and say nothing about the role
GENERIC_WORDS = {
    "ability", "applicant", "benefit", "business", "candidate", "company", "culture",
    "day", "degree", "employee", "environment", "etc", "experience", "good", "job",
    "knowledge", "member", "opportunity", "people", "plus", "position", "qualification",
    "requirement", "responsibility", "role", "salary", "skill", "strong", "team",
    "time", "understanding", "work", "year", "bachelor", "master", "field", "world",
    "minimum", "hand", "project", "development", "internship", "basic",
}


@lru_cache
def _load_nlp():
    try:
        import spacy

        return spacy.load(MODEL_NAME, disable=["ner"])
    except (ImportError, OSError):
        logger.warning("spaCy model %s not available; keyword extraction disabled", MODEL_NAME)
        return None


def extract_keywords(text: str, exclude: set[str], limit: int = 15) -> list[str] | None:
    """Return the most frequent meaningful noun phrases, or None if spaCy is unavailable."""
    nlp = _load_nlp()
    if nlp is None:
        return None

    doc = nlp(text[:MAX_CHARS])
    counts: Counter[str] = Counter()
    for chunk in doc.noun_chunks:
        words = [t.text.lower() for t in chunk if t.is_alpha and not t.is_stop]
        words = [w for w in words if w not in GENERIC_WORDS]
        if not words or len(words) > 3:
            continue
        phrase = " ".join(words)
        if len(phrase) < 3 or phrase in exclude:
            continue
        counts[phrase] += 1
    return [phrase for phrase, _ in counts.most_common(limit)]