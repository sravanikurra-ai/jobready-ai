from app.services import linkedin_improver
from app.services.linkedin_improver import improve_profile
from app.services.rewrite_guard import unsupported_claims

FACTS = "Final-year student. Built a web app in Python that tracks attendance for 120 students."
GOOD_ABOUT = (
    "I am a final-year student who builds small web applications in Python. One project I "
    "built tracks attendance for 120 students, and it taught me how to turn a simple idea "
    "into a working tool. I am looking for an entry-level role where I can keep learning "
    "and building useful software."
)


def test_faithful_text_passes_the_guard():
    text = "Student who built a Python web app tracking attendance for 120 students"
    assert unsupported_claims(FACTS, text) == []


def test_new_number_is_rejected():
    problems = unsupported_claims(FACTS, "Built a Python app for 500 students")
    assert any("500" in p for p in problems)


def test_new_skill_is_rejected():
    problems = unsupported_claims(FACTS, "Built a Python app with Docker")
    assert any("Docker" in p for p in problems)


def test_inflated_status_is_rejected():
    problems = unsupported_claims(FACTS, "Expert in Python")
    assert any("expert" in p for p in problems)


def test_placeholder_is_allowed():
    assert unsupported_claims(FACTS, "Built a Python web app for [number of users] students") == []


def test_accepted_drafts(monkeypatch):
    monkeypatch.setattr(
        linkedin_improver,
        "generate_json",
        lambda system, prompt: {
            "headline_options": ["Student | Python | Web apps"],
            "about": GOOD_ABOUT,
            "questions": ["How many people used it?"],
        },
    )
    result = improve_profile(FACTS, "Junior Developer", ["Python"])
    assert result.generated_by == "ai"
    assert result.headline_options == ["Student | Python | Web apps"]
    assert result.about == GOOD_ABOUT
    assert result.questions == ["How many people used it?"]
    assert result.problems == []


def test_invented_facts_are_rejected_after_one_retry(monkeypatch):
    calls = []

    def inventive(system, prompt):
        calls.append(prompt)
        return {
            "headline_options": ["Expert Docker engineer"],
            "about": "I led a team of 500 engineers and cut costs a lot using Docker.",
            "questions": [],
        }

    monkeypatch.setattr(linkedin_improver, "generate_json", inventive)
    result = improve_profile(FACTS, "Junior Developer", [])
    assert result.headline_options == []
    assert result.about is None
    assert any("500" in p for p in result.problems)
    assert len(calls) == 2
    assert "rejected" in calls[1]  # the retry told the model what was wrong
    assert "No safe draft" in result.note