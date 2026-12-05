"""JSON shapes for interview question sets."""

from typing import Literal

from pydantic import BaseModel, Field

ID_PATTERN = r"^[0-9a-f]{32}$"

INTERVIEW_DISCLAIMER = (
    "These are PRACTICE questions written by an AI or from generic templates. They are not "
    "questions from any real employer's interviews. Project questions use only what is on "
    "your resume. Use the answer tips as prompts, then answer in your own words and only "
    "with things that are true."
)

Category = Literal["technical", "hr", "behavioral", "scenario", "project"]
Difficulty = Literal["easy", "medium", "hard"]


class QuestionRequest(BaseModel):
    jd_id: str = Field(pattern=ID_PATTERN)
    resume_id: str | None = Field(default=None, pattern=ID_PATTERN)
    per_group: int = Field(default=3, ge=1, le=5)
    use_llm: bool = True


class Question(BaseModel):
    category: Category
    difficulty: Difficulty
    question: str
    focus: str | None = None  # the skill or the resume project this is about
    why_asked: str = ""
    answer_tips: list[str] = Field(default_factory=list)
    star_guidance: list[str] = Field(default_factory=list)  # behavioral questions only
    source: Literal["ai", "template"]


class QuestionSet(BaseModel):
    set_id: str
    jd_id: str
    resume_id: str | None = None
    role: str | None = None
    created_at: str
    questions: list[Question] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = INTERVIEW_DISCLAIMER