from app.llm.gateway import LLMError
from app.services import question_generator
from app.services.jd_parser import parse_jd_text
from app.services.question_generator import (
    CATEGORIES,
    DIFFICULTIES,
    build_question_set,
    fact_problems,
    resume_entries,
)
from app.services.resume_parser import parse_resume_text
from tests.helpers import SAMPLE_RESUME_TEXT
from tests.jd_samples import SAMPLE_JD

PROJECT = "Student Attendance Tracker"


def _jd():
    return parse_jd_text(SAMPLE_JD, "b" * 32)


def _resume():
    return parse_resume_text(SAMPLE_RESUME_TEXT, [], "a" * 32, "sample.txt")


def _fake(monkeypatch, questions):
    monkeypatch.setattr(
        question_generator, "generate_json", lambda system, prompt: {"questions": questions}
    )


def _of(result, category):
    return [q for q in result.questions if q.category == category]


def test_resume_entries_names_projects_and_jobs():
    names = list(resume_entries(_resume()))
    assert PROJECT in names
    assert "Python Developer Intern at Acme Tech" in names


def test_templates_cover_all_five_groups():
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=False)
    for category in CATEGORIES:
        assert len(_of(result, category)) == 2
    assert all(q.source == "template" for q in result.questions)
    assert any(PROJECT in q.question for q in _of(result, "project"))


def test_no_resume_means_no_project_questions():
    result = build_question_set(_jd(), None, per_group=2, use_llm=False)
    assert _of(result, "project") == []
    assert any("No resume" in w for w in result.warnings)


def test_behavioral_questions_carry_star_guidance():
    result = build_question_set(_jd(), None, per_group=2, use_llm=False)
    assert all(len(q.star_guidance) == 4 for q in _of(result, "behavioral"))
    assert all(q.star_guidance == [] for q in _of(result, "technical"))


def test_questions_are_ordered_easy_to_hard_inside_each_group():
    result = build_question_set(_jd(), _resume(), per_group=3, use_llm=False)
    for category in CATEGORIES:
        order = [DIFFICULTIES.index(q.difficulty) for q in _of(result, category)]
        assert order == sorted(order)


def test_ai_question_is_accepted(monkeypatch):
    _fake(monkeypatch, [{
        "category": "technical", "difficulty": "easy",
        "question": "What is Docker used for in a Python project?",
        "focus": "Docker", "why_asked": "Basics", "answer_tips": ["Give an example"],
    }])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    ai = [q for q in result.questions if q.source == "ai"]
    assert len(ai) == 1
    assert ai[0].answer_tips == ["Give an example"]
    assert len(_of(result, "technical")) == 2  # topped up with a template


def test_project_question_about_unknown_project_is_dropped(monkeypatch):
    _fake(monkeypatch, [{
        "category": "project", "difficulty": "easy",
        "question": "Walk me through your Moon Rover project in detail.", "focus": "Moon Rover",
    }])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    assert all("Moon Rover" not in q.question for q in result.questions)
    assert all(q.source == "template" for q in _of(result, "project"))


def test_project_question_with_invented_skill_is_dropped(monkeypatch):
    _fake(monkeypatch, [{
        "category": "project", "difficulty": "hard", "focus": PROJECT,
        "question": f"How did you deploy the {PROJECT} with Kubernetes?",
    }])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    assert all("Kubernetes" not in q.question for q in _of(result, "project"))


def test_project_question_with_invented_number_is_dropped(monkeypatch):
    _fake(monkeypatch, [{
        "category": "project", "difficulty": "medium", "focus": PROJECT,
        "question": f"How did you scale the {PROJECT} to 5000 users?",
    }])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    assert all("5000" not in q.question for q in result.questions)


def test_faithful_project_question_is_accepted_and_focus_normalised(monkeypatch):
    _fake(monkeypatch, [{
        "category": "project", "difficulty": "medium", "focus": PROJECT.lower(),
        "question": f"Why did you choose Flask for the {PROJECT}?",
    }])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    ai = [q for q in _of(result, "project") if q.source == "ai"]
    assert len(ai) == 1 and ai[0].focus == PROJECT


def test_urls_are_stripped_and_bad_items_ignored(monkeypatch):
    _fake(monkeypatch, [
        {"category": "technical", "difficulty": "easy",
         "question": "Explain Python decorators. See https://evil.example/x for details?"},
        {"category": "nonsense", "question": "This category does not exist at all"},
        {"category": "hr", "question": "Short?"},
        "not a dict",
    ])
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    assert all("evil.example" not in q.question for q in result.questions)
    assert all(q.question != "Short?" for q in result.questions)


def test_llm_failure_falls_back_to_templates(monkeypatch):
    def broken(system, prompt):
        raise LLMError("quota used up")

    monkeypatch.setattr(question_generator, "generate_json", broken)
    result = build_question_set(_jd(), _resume(), per_group=2, use_llm=True)
    assert len(result.questions) == 10
    assert any("quota used up" in w for w in result.warnings)


def test_fact_problems_helper():
    facts = "Built a Flask app for 120 students"
    assert fact_problems(facts, "Why Flask for 120 students?") == []
    assert fact_problems(facts, "Why Flask for 500 students?")
    assert fact_problems(facts, "Why Docker?")