"""JSON shapes for mock interview sessions."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.interview import ID_PATTERN, Category, Difficulty, Question

MOCK_DISCLAIMER = (
    "Scores are an ESTIMATE from simple rules plus an AI's opinion. They are not what a real "
    "interviewer would give, and the readiness score does not predict job offers. Model "
    "answers use only facts from your answer and resume: read every word, keep only what is "
    "true, and say it in your own voice."
)


class MockStartRequest(BaseModel):
    jd_id: str = Field(pattern=ID_PATTERN)
    resume_id: str | None = Field(default=None, pattern=ID_PATTERN)
    question_set_id: str | None = Field(default=None, pattern=ID_PATTERN)
    num_questions: int = Field(default=5, ge=3, le=10)
    follow_ups: bool = True
    use_llm: bool = True


class AnswerRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    answer: str = Field(default="", max_length=4000)
    skip: bool = False

    @model_validator(mode="after")
    def need_answer_or_skip(self) -> Self:
        if not self.skip and not self.answer:
            raise ValueError("Write an answer, or set skip to true.")
        return self


class AskedQuestion(BaseModel):
    number: int  # position in the session, counting follow-ups
    kind: Literal["main", "follow_up"]
    category: Category
    difficulty: Difficulty
    question: str
    focus: str | None = None
    star_guidance: list[str] = Field(default_factory=list)


class LanguageFix(BaseModel):
    original: str  # always a quote from your answer
    corrected: str
    reason: str


class Feedback(BaseModel):
    score: float  # 0-10, in steps of 0.5
    scored_by: Literal["ai", "rules"]
    rule_score: float
    cap_note: str | None = None
    issue_tags: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    technical_notes: list[str] = Field(default_factory=list)  # the AI's opinion: verify
    language_fixes: list[LanguageFix] = Field(default_factory=list)
    better_answer: str | None = None
    better_answer_note: str = ""
    better_answer_problems: list[str] = Field(default_factory=list)
    questions_for_you: list[str] = Field(default_factory=list)  # what only YOU can supply
    notes: list[str] = Field(default_factory=list)


class Turn(BaseModel):
    question: AskedQuestion
    answer: str
    skipped: bool = False
    feedback: Feedback


class CategoryResult(BaseModel):
    category: Category
    average: float
    count: int


class DayPlan(BaseModel):
    day: int
    focus: str
    tasks: list[str]


class Report(BaseModel):
    readiness_score: int  # 0-100, an estimate
    readiness_label: str
    average_score: float
    answered: int
    skipped: int
    not_asked: int
    category_results: list[CategoryResult] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    focus_skills: list[str] = Field(default_factory=list)
    plan: list[DayPlan] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = MOCK_DISCLAIMER


class MockSession(BaseModel):
    session_id: str
    resume_id: str | None = None
    jd_id: str
    role: str | None = None
    created_at: str
    status: Literal["in_progress", "finished"] = "in_progress"
    use_llm: bool
    follow_ups: bool
    queue: list[Question] = Field(default_factory=list)
    current: AskedQuestion | None = None
    turns: list[Turn] = Field(default_factory=list)
    report: Report | None = None
    warnings: list[str] = Field(default_factory=list)


class SessionView(BaseModel):
    session_id: str
    jd_id: str
    resume_id: str | None = None
    role: str | None = None
    status: Literal["in_progress", "finished"]
    answered: int
    questions_left: int
    current: AskedQuestion | None = None
    turns: list[Turn] = Field(default_factory=list)
    report: Report | None = None
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = MOCK_DISCLAIMER


class AnswerResult(BaseModel):
    feedback: Feedback
    next_question: AskedQuestion | None = None
    status: Literal["in_progress", "finished"]
    report: Report | None = None