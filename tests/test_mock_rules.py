from app.schemas.interview import Question
from app.schemas.mock import AskedQuestion
from app.services.mock_interview import rule_score, select_questions
from tests.mock_samples import STRONG_ANSWER, TECH_ANSWER

DEADLINE = "Describe a time you faced a tight deadline. How did you handle it?"


def _q(category="behavioral", text=DEADLINE, focus=None):
    return AskedQuestion(
        number=1, kind="main", category=category, difficulty="medium", question=text, focus=focus
    )


def test_strong_behavioral_answer_scores_high_with_no_issues():
    result = rule_score(_q(), STRONG_ANSWER)
    assert result.raw >= 8
    assert result.tags == []
    assert result.cap == 10.0


def test_weak_answer_is_capped_and_tagged():
    result = rule_score(_q(), "I don't know.")
    assert result.raw < 2
    assert result.cap == 2.0
    assert "too_short" in result.tags
    assert "limited" in result.cap_note


def test_length_cap_for_a_thirty_word_answer():
    result = rule_score(_q("technical", "What is Docker?", "Docker"), " ".join(["Docker"] * 30))
    assert result.cap == 6.0
    assert result.cap_note is not None


def test_good_technical_answer():
    question = _q("technical", "In your own words, what is Docker and what is it used for?", "Docker")
    result = rule_score(question, TECH_ANSWER)
    assert result.raw >= 8
    assert "unstructured" not in result.tags


def test_off_topic_answer_is_flagged():
    text = (
        "I like cooking pasta on weekends with fresh tomatoes and basil from the garden "
        "near my house every single week."
    )
    assert "off_topic" in rule_score(_q(), text).tags


def test_behavioral_answer_without_star_or_first_person():
    text = "The team worked hard and the deadline was met because everyone helped each other well."
    tags = rule_score(_q(), text).tags
    assert "no_star_structure" in tags
    assert "no_ownership" in tags


def test_select_questions_follows_interview_order():
    def make(category, n):
        return [
            Question(category=category, difficulty="easy", question=f"{category} question {i}?",
                     source="template")
            for i in range(n)
        ]

    pool = make("hr", 2) + make("technical", 2) + make("project", 1) + make("behavioral", 1) + make("scenario", 1)
    chosen = select_questions(pool, 5)
    assert [q.category for q in chosen] == ["hr", "technical", "project", "behavioral", "scenario"]