import pytest
from pydantic import ValidationError

from app.schemas.linkedin import LinkedInRequest
from app.services.jd_parser import parse_jd_text
from app.services.linkedin_reviewer import (
    SECTION_MAX,
    review_profile,
    split_profile_sections,
)
from app.services.resume_parser import parse_resume_text
from tests.helpers import SAMPLE_RESUME_TEXT
from tests.linkedin_samples import GOOD, JD_TEXT, WEAK


def _review(profile, jd=None, resume=None, role=None):
    payload = LinkedInRequest(**profile, target_role=role)
    return review_profile(payload, jd, resume, use_llm=False)


def _section(review, key):
    return next(s for s in review.sections if s.key == key)


def _check(section, label):
    return next(c for c in section.checks if c.label == label)


def test_section_weights_add_up_to_100():
    assert sum(SECTION_MAX.values()) == 100


def test_good_profile_scores_high():
    review = _review(GOOD)
    assert review.total_score >= 80
    assert all(s.provided for s in review.sections)


def test_weak_profile_scores_much_lower():
    assert _review(WEAK).total_score < 40
    assert _review(WEAK).total_score < _review(GOOD).total_score


def test_filler_words_are_flagged():
    about = _section(_review(WEAK), "about")
    assert _check(about, "Avoids filler words").status == "missing"


def test_weak_experience_lines_are_reported():
    review = _review(WEAK)
    assert any("Responsible for" in issue for w in review.weak_lines for issue in w.issues)


def test_sections_not_pasted_are_left_out_and_rescaled():
    review = _review({"headline": GOOD["headline"]})
    assert not _section(review, "about").provided
    assert review.total_score == 100
    assert any("rescaled" in w for w in review.warnings)


def test_headline_role_check_uses_target_role():
    match = _section(_review(GOOD, role="Junior AI Engineer"), "headline")
    assert _check(match, "Names the target role").status == "good"
    other = _section(_review(GOOD, role="Data Analyst"), "headline")
    assert _check(other, "Names the target role").status == "missing"


def test_keyword_buckets_with_jd_and_resume():
    jd = parse_jd_text(JD_TEXT, "b" * 32)
    resume = parse_resume_text(SAMPLE_RESUME_TEXT, [], "a" * 32, "sample.txt")
    review = _review({"skills": "Python, SQL"}, jd=jd, resume=resume)
    keywords = review.keywords
    assert keywords is not None
    assert keywords.target_keywords[:2] == ["Python", "Docker"]
    assert keywords.in_profile == ["Python"]
    assert keywords.on_resume_not_in_profile == ["Docker"]
    assert keywords.not_yet_shown == ["Kubernetes"]
    skills = _section(review, "skills")
    assert _check(skills, "Top skills match the job").status == "good"


def test_no_jd_means_a_warning_and_no_keywords():
    review = _review(GOOD)
    assert review.keywords is None
    assert any("No job description" in w for w in review.warnings)


def test_split_profile_sections():
    text = "HEADLINE\nAI Engineer\n\nABOUT:\nI build things.\nMore text.\n\nSKILLS\nPython, SQL"
    parts = split_profile_sections(text)
    assert parts["headline"] == "AI Engineer"
    assert parts["about"] == "I build things.\nMore text."
    assert parts["skills"] == "Python, SQL"
    assert parts["projects"] == ""


def test_request_needs_at_least_one_section():
    with pytest.raises(ValidationError):
        LinkedInRequest()