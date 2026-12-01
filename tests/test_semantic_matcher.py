import pytest

from app.services.semantic_matcher import best_matches

pytest.importorskip("chromadb")  # skipped automatically when chromadb is not installed


def _matches(requirements, lines):
    result = best_matches(requirements, lines)
    if result is None:
        pytest.skip("Embedding model unavailable (offline on first run?)")
    return result


def test_closest_meaning_is_chosen():
    lines = [
        "Built REST APIs with FastAPI for an internal tool",
        "Organized a college cooking club event",
    ]
    matches = _matches(
        ["Develop and maintain backend API services", "Plan community food events"], lines
    )
    assert matches[0].resume_line.startswith("Built REST")
    assert matches[1].resume_line.startswith("Organized")
    assert all(0.0 <= m.similarity <= 1.0 for m in matches)


def test_identical_text_is_nearly_identical_in_meaning():
    match = _matches(["Built REST APIs"], ["Built REST APIs"])[0]
    assert match.similarity > 0.95