from app.services.gap_analyzer import analyze_gaps
from app.services.jd_parser import parse_jd_text
from app.services.resume_parser import parse_resume_text
from tests.helpers import SAMPLE_RESUME_TEXT
from tests.jd_samples import SAMPLE_JD


def _resume():
    return parse_resume_text(SAMPLE_RESUME_TEXT, [], "a" * 32, "sample.txt")


def _jd(text: str = SAMPLE_JD):
    return parse_jd_text(text, "b" * 32)


def _by_name(report):
    return {g.skill: g for g in report.gaps}


def test_missing_and_unproven_are_told_apart():
    gaps = _by_name(analyze_gaps(_resume(), _jd()))
    assert gaps["AWS"].kind == "missing"
    assert gaps["Kubernetes"].kind == "missing"
    assert gaps["Redis"].kind == "missing"
    assert gaps["SQL"].kind == "unproven"  # listed, but not shown in any project or job


def test_demonstrated_skills_are_not_gaps():
    names = set(_by_name(analyze_gaps(_resume(), _jd())))
    assert "Python" not in names  # shown in the project header
    assert "FastAPI" not in names  # shown in the experience bullet


def test_soft_skills_are_reported_but_not_planned():
    report = analyze_gaps(_resume(), _jd())
    assert "Communication" not in _by_name(report)
    assert "Communication" in report.ignored_soft_skills


def test_priorities_are_consecutive_and_required_beats_preferred():
    jd = _jd("Requirements\n- Must know Terraform\nNice to have\n- Experience with Redis is a plus")
    report = analyze_gaps(_resume(), jd)
    assert [g.priority for g in report.gaps] == list(range(1, len(report.gaps) + 1))
    assert report.gaps[0].skill == "Terraform"


def test_missing_certification_is_a_gap():
    jd = _jd("Requirements\n- PMP certification is a plus\n- Python")
    gaps = _by_name(analyze_gaps(_resume(), jd))
    assert gaps["PMP"].category == "certification"
    assert gaps["PMP"].kind == "missing"


def test_certification_already_on_resume_is_not_a_gap():
    jd = _jd("Requirements\n- AWS Cloud Practitioner certification is a plus")
    assert "AWS Certified Cloud Practitioner" not in _by_name(analyze_gaps(_resume(), jd))