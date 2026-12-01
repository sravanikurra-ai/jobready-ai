from app.services.jd_parser import parse_jd_text
from tests.jd_samples import NO_HEADINGS_JD, SAMPLE_JD


def _parse(text: str = SAMPLE_JD, title: str | None = None):
    return parse_jd_text(text, "b" * 32, title)


def _names(parsed, importance: str) -> set[str]:
    return {s.name for s in parsed.skills if s.importance == importance}


def test_title_and_seniority():
    parsed = _parse()
    assert parsed.title == "Backend Developer Intern"
    assert parsed.seniority == "intern"


def test_required_skills():
    expected = {"Python", "SQL", "Git", "REST APIs", "Communication", "Teamwork"}
    assert _names(_parse(), "required") == expected


def test_preferred_skills():
    assert _names(_parse(), "preferred") == {"AWS", "Kubernetes", "Redis"}


def test_mentioned_skills_come_from_responsibilities():
    expected = {"FastAPI", "Unit Testing", "Pytest", "PostgreSQL", "Docker"}
    assert expected <= _names(_parse(), "mentioned")


def test_experience_range():
    experience = _parse().experience
    assert experience is not None
    assert (experience.min_years, experience.max_years) == (0, 2)
    assert experience.text == "0-2 years"


def test_education_and_responsibilities():
    parsed = _parse()
    assert len(parsed.education_requirements) == 1
    assert "Bachelor" in parsed.education_requirements[0]
    assert len(parsed.responsibilities) == 3


def test_sections_found():
    found = set(_parse().sections_found)
    assert {"about", "responsibilities", "required", "preferred", "benefits"} <= found


def test_evidence_is_the_original_sentence():
    python = next(s for s in _parse().skills if s.name == "Python")
    assert python.evidence == "Strong knowledge of Python and SQL."


def test_mentions_are_counted():
    python = next(s for s in _parse().skills if s.name == "Python")
    assert python.mentions == 2  # responsibilities + requirements


def test_company_and_benefit_sections_are_ignored():
    names = {s.name for s in _parse().skills}
    assert "Terraform" not in names  # only in 'About Us'
    assert "Figma" not in names  # only in 'Benefits'


def test_no_headings_uses_wording_cues():
    parsed = _parse(NO_HEADINGS_JD)
    assert _names(parsed, "required") == {"Excel", "SQL"}
    assert _names(parsed, "preferred") == {"Tableau"}
    assert parsed.seniority == "entry"
    assert parsed.sections_found == []
    assert any("headings" in w for w in parsed.warnings)


def test_preferred_cue_overrides_required_section():
    text = "Requirements\n- Python\n- Experience with Docker is a plus\n- Must know Git"
    parsed = _parse(text)
    assert _names(parsed, "required") == {"Python", "Git"}
    assert _names(parsed, "preferred") == {"Docker"}


def test_seniority_from_years_when_title_has_no_level():
    parsed = _parse("Data Engineer\nRequirements\n- 6+ years of experience in data engineering")
    assert parsed.title == "Data Engineer"
    assert parsed.experience is not None and parsed.experience.min_years == 6
    assert parsed.seniority == "senior"


def test_title_label():
    parsed = _parse("Job Title: Data Analyst\nRequirements\n- SQL and Excel")
    assert parsed.title == "Data Analyst"

def test_unlisted_heading_and_title_in_sentence():
    text = (
        "We seek a Junior AI Engineer with 2 years of experience.\n"
        "Key Duties\nModel Development & Support\n- Build ML models.\n"
        "Required Skills & Qualifications\nProgramming: Python (pandas, NumPy)\n"
        "Bonus: Knowledge of AWS"
    )
    parsed = parse_jd_text(text, "c" * 32)
    assert parsed.title == "Junior AI Engineer"
    assert parsed.seniority == "entry"
    assert {s.name for s in parsed.skills if s.importance == "required"} >= {"Python", "Pandas"}
    assert "Model Development & Support" not in parsed.responsibilities