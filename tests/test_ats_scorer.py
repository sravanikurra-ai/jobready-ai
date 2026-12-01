from app.services.ats_scorer import jd_terms, score_resume
from app.services.jd_parser import parse_jd_text
from app.services.resume_parser import parse_resume_text
from tests.helpers import SAMPLE_RESUME_TEXT
from tests.jd_samples import SAMPLE_JD

WEAK_RESUME = """Jane Roe
jane@example.com | 9876543210

EXPERIENCE
Intern | Beta Corp | 2023 - 2024
- Responsible for testing the software
- Helped the team with daily tasks
"""


def _resume(text: str = SAMPLE_RESUME_TEXT):
    return parse_resume_text(text, [], "a" * 32, "sample.txt")


def _jd(text: str = SAMPLE_JD):
    return parse_jd_text(text, "b" * 32)


def _component(report, key: str):
    return next(c for c in report.components if c.key == key)


def test_weights_add_up_to_100():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert sum(c.max_points for c in report.components) == 100
    assert len(report.components) == 6
    assert 0 <= report.total_score <= 100


def test_total_matches_components_when_all_applicable():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    if all(c.applicable for c in report.components):
        assert report.total_score == round(sum(c.points for c in report.components))


def test_missing_skills_found():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    missing = {m.name: m.importance for m in report.missing_skills}
    assert {"AWS", "Kubernetes", "Redis"} <= set(missing)
    assert missing["AWS"] != "required"
    assert "Python" not in missing
    assert "Docker" not in missing


def test_soft_skills_are_not_scored_or_listed_as_missing():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert "Communication" not in {m.name for m in report.missing_skills}
    skills = _component(report, "skills")
    assert any("Soft skills" in d for d in skills.details)


def test_demonstrated_skill_beats_listed_skill():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    skills = _component(report, "skills")
    assert any("Listed but not shown" in d and "SQL" in d for d in skills.details)


def test_complete_resume_gets_full_section_marks():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert _component(report, "sections").points == 15.0


def test_action_verbs_and_impact_on_sample():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert _component(report, "action_verbs").points == 10.0
    assert _component(report, "impact").points == 15.0


def test_weak_resume_scores_lower_and_flags_bullets():
    good = score_resume(_resume(), _jd(), use_semantic=False)
    weak = score_resume(_resume(WEAK_RESUME), _jd(), use_semantic=False)
    assert weak.total_score < good.total_score
    assert any("Responsible for" in i for w in weak.weak_bullets for i in w.issues)
    assert "Education section" in weak.missing_sections
    assert weak.improvement_tips


def test_skills_not_applicable_when_jd_has_no_technical_skills():
    jd = _jd("We are a friendly company that values teamwork. Come and join our cheerful crew.")
    report = score_resume(_resume(), jd, use_semantic=False)
    skills = _component(report, "skills")
    assert skills.applicable is False
    assert 0 <= report.total_score <= 100
    assert any("rescaled" in w for w in report.warnings)


def test_jd_terms_exclude_skill_words():
    jd = _jd("Responsibilities\n- Build classification and forecasting models using Python.")
    terms = jd_terms(jd)
    assert "classification" in terms
    assert "python" not in terms


def test_semantic_off_means_not_used():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert report.semantic_used is False
    assert report.semantic_matches == []


def test_report_always_says_estimate():
    report = score_resume(_resume(), _jd(), use_semantic=False)
    assert "estimate" in report.disclaimer.lower()