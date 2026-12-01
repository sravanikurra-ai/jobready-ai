import pytest

from app.services.ats_text import (
    has_measurable_impact,
    starts_with_action_verb,
    stem,
    weak_start,
)


@pytest.mark.parametrize(
    "bullet",
    [
        "Built REST endpoints for an internal tool",
        "Reduced load time by 30%",
        "Designed a database schema",
        "Led a team of four students",
        "Fine-tuned a small language model",
        "Planned the sprint backlog",
        "Optimised SQL queries",
    ],
)
def test_strong_action_verbs(bullet):
    assert starts_with_action_verb(bullet)


@pytest.mark.parametrize(
    "bullet",
    [
        "Responsible for testing the software",
        "Helped the team with daily tasks",
        "Worked on a web application",
        "Python and SQL were used",
    ],
)
def test_weak_or_missing_action_verbs(bullet):
    assert not starts_with_action_verb(bullet)


def test_weak_start_returns_the_phrase():
    assert weak_start("Responsible for testing") == "Responsible for"
    assert weak_start("Built a thing") is None


@pytest.mark.parametrize(
    "bullet",
    ["Reduced time by 30%", "Tracked 120 students", "Processed 2.5 GB of logs", "Cut cost by $500"],
)
def test_impact_detected(bullet):
    assert has_measurable_impact(bullet)


@pytest.mark.parametrize(
    "bullet",
    ["Worked there in 2024", "Interned from 2021-2022", "Used Python3 and S3", "Built an API"],
)
def test_impact_not_triggered_by_years_or_names(bullet):
    assert not has_measurable_impact(bullet)


def test_stem_groups_word_forms():
    assert stem("models") == stem("modeling") == stem("model")
    assert stem("classes") == "class"