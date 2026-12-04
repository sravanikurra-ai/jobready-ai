"""JSON shapes for the LinkedIn profile review."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.ats import WeakBullet

ID_PATTERN = r"^[0-9a-f]{32}$"

LINKEDIN_DISCLAIMER = (
    "This review is an ESTIMATE from our own transparent checklist. It is not LinkedIn's "
    "algorithm (which is not public) and not a prediction of recruiter views or job offers. "
    "AI-written drafts use only facts from the text you pasted (and your resume, if you "
    "linked one), but they can still be wrong or awkward. Read every word and keep only "
    "what is true."
)


class LinkedInRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    headline: str = Field(default="", max_length=600)
    about: str = Field(default="", max_length=6000)
    experience: str = Field(default="", max_length=8000)
    skills: str = Field(default="", max_length=3000)
    projects: str = Field(default="", max_length=6000)
    target_role: str | None = Field(default=None, max_length=120)
    jd_id: str | None = Field(default=None, pattern=ID_PATTERN)
    resume_id: str | None = Field(default=None, pattern=ID_PATTERN)
    use_llm: bool = True

    @model_validator(mode="after")
    def need_at_least_one_section(self) -> Self:
        sections = [self.headline, self.about, self.experience, self.skills, self.projects]
        if not any(sections):
            raise ValueError("Paste at least one profile section.")
        return self


class SectionCheck(BaseModel):
    label: str
    status: Literal["good", "partial", "missing"]
    points: float
    max_points: float
    note: str


class SectionScore(BaseModel):
    key: str
    label: str
    provided: bool
    max_points: float
    points: float
    summary: str
    checks: list[SectionCheck] = Field(default_factory=list)


class KeywordSuggestions(BaseModel):
    target_keywords: list[str]
    in_profile: list[str]
    on_resume_not_in_profile: list[str]  # true for you, so safe to add
    not_yet_shown: list[str]  # add only once you really have the skill
    note: str


class ImprovedProfile(BaseModel):
    generated_by: Literal["ai", "none"]
    headline_options: list[str] = Field(default_factory=list)
    about: str | None = None
    questions: list[str] = Field(default_factory=list)  # what only YOU can supply
    problems: list[str] = Field(default_factory=list)
    note: str


class LinkedInReview(BaseModel):
    review_id: str
    resume_id: str | None = None
    jd_id: str | None = None
    target_role: str | None = None
    created_at: str
    total_score: int
    sections: list[SectionScore]
    keywords: KeywordSuggestions | None = None
    weak_lines: list[WeakBullet] = Field(default_factory=list)
    improved: ImprovedProfile
    tips: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = LINKEDIN_DISCLAIMER