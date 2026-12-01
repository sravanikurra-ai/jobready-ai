import pytest

from app.services.keyword_extractor import _load_nlp, extract_keywords

pytestmark = pytest.mark.skipif(_load_nlp() is None, reason="spaCy model not installed")


def test_returns_candidates_without_excluded_terms():
    text = (
        "We build data pipelines and maintain the payment gateway. "
        "The payment gateway handles refunds and data pipelines run nightly."
    )
    result = extract_keywords(text, exclude={"payment gateway"})
    assert isinstance(result, list)
    assert "payment gateway" not in result
    assert len(result) <= 15


def test_generic_words_are_dropped():
    result = extract_keywords("The team needs strong experience and ability.", exclude=set())
    assert "experience" not in result
    assert "ability" not in result