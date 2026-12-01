from app.services.resume_parser import _heading_key, parse_resume_text
from tests.helpers import SAMPLE_RESUME_TEXT


def _parse(text: str = SAMPLE_RESUME_TEXT):
    return parse_resume_text(text, [], "a" * 32, "sample.txt")


def test_contact_extracted():
    contact = _parse().contact
    assert contact.name == "John Doe"
    assert contact.email == "john.doe@example.com"
    assert contact.phone == "+91 98765 43210"
    assert contact.linkedin == "https://linkedin.com/in/johndoe"
    assert contact.github == "https://github.com/johndoe"


def test_all_sections_found():
    found = set(_parse().sections_found)
    assert {"summary", "education", "skills", "experience", "projects"} <= found


def test_skills_split_respects_parentheses():
    skills = _parse().skills
    assert "Python" in skills
    assert "FastAPI (REST APIs, Pydantic)" in skills
    assert "Languages" not in skills


def test_experience_entry():
    entries = _parse().experience
    assert len(entries) == 1
    assert "Python Developer Intern" in entries[0].header
    assert entries[0].dates == "Jun 2024 - Aug 2024"
    assert len(entries[0].details) == 2


def test_education_two_entries():
    entries = _parse().education
    assert len(entries) == 2
    assert "B.Tech" in entries[0].header
    assert "CGPA: 8.4" in entries[0].details
    assert entries[1].dates == "2019 - 2021"


def test_projects_and_lists():
    parsed = _parse()
    assert parsed.projects[0].header.startswith("Student Attendance Tracker")
    assert len(parsed.projects[0].details) == 1
    assert len(parsed.certifications) == 2
    assert parsed.achievements == ["Finalist in college hackathon 2024"]


def test_warnings_for_tiny_document():
    parsed = _parse("hello")
    assert any("little text" in w for w in parsed.warnings)
    assert any("No email" in w for w in parsed.warnings)


def test_wrapped_bullet_lines_are_joined():
    text = "EXPERIENCE\nDev | Co | 2020 - 2021\n- Built a long\nfeature quickly"
    entry = _parse(text).experience[0]
    assert entry.details == ["Built a long feature quickly"]


def test_heading_aliases():
    assert _heading_key("Technical Skills:") == "skills"
    assert _heading_key("WORK EXPERIENCE") == "experience"
    assert _heading_key("Awards & Achievements") == "achievements"
    assert _heading_key("Built a REST API for a team of five people at a startup") is None