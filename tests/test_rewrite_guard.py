import pytest

from app.services.rewrite_guard import check_rewrite

ORIGINAL = "Built AI app for natural language search of YouTube video transcripts"


def test_faithful_rewrite_is_accepted():
    rewrite = "Built an AI application for natural language search across YouTube video transcripts"
    assert check_rewrite(ORIGINAL, rewrite) == []


def test_invented_number_is_rejected():
    problems = check_rewrite("Built a web app", "Built a web app used by 500 students")
    assert any("numbers" in p and "500" in p for p in problems)


def test_placeholder_is_allowed_because_it_asks_for_the_real_number():
    rewrite = "Built a web app used by [number of users] students"
    assert check_rewrite("Built a web app", rewrite) == []


def test_invented_skill_is_rejected():
    problems = check_rewrite("Built a web app", "Built a web app using Docker and Kubernetes")
    assert any("skills" in p and "Docker" in p for p in problems)


def test_invented_leadership_is_rejected():
    problems = check_rewrite("Worked on a team project", "Led a team project")
    assert any("led" in p for p in problems)


def test_leadership_word_is_fine_when_the_original_has_it():
    original = "Led a team of 4 students on a project"
    assert check_rewrite(original, "Led a team of 4 students to deliver a project") == []


def test_invented_outcome_is_rejected():
    problems = check_rewrite(
        "Used NLP for question matching", "Improved question matching using NLP"
    )
    assert any("improved" in p for p in problems)


def test_number_formatting_differences_do_not_matter():
    assert check_rewrite("Processed 1,000 rows", "Processed 1000 rows of data") == []


def test_identical_and_empty_rewrites_are_rejected():
    assert check_rewrite("Built a web app", "Built a web app")
    assert check_rewrite("Built a web app", "   ")


@pytest.mark.parametrize("rewrite", ["Built it", "Built " + "very " * 45 + "large app"])
def test_length_limits(rewrite):
    assert any("words" in p for p in check_rewrite("Built a web app", rewrite))