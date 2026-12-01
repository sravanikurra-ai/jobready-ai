"""The exact JSON shape of an ATS report."""

from typing import Literal

from pydantic import BaseModel, Field

DISCLAIMER = (
    "This is an ESTIMATE from our own transparent formula. Real employer ATS software does "
    "not publish how it scores, and many systems do not auto-reject by score at all. Only "
    "the extracted text is analysed (not columns, tables, fonts or graphics). Use this to "
    "find things to improve, not as a pass/fail prediction."
)


class ATSRequest(BaseModel):
    resume_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    jd_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    use_semantic: bool = True


class ComponentScore(BaseModel):
    key: str
    label: str
    max_points: float
    points: float
    applicable: bool = True
    summary: str
    details: list[str] = Field(default_factory=list)


class MissingSkill(BaseModel):
    name: str
    category: str
    importance: Literal["required", "preferred", "mentioned"]


class WeakBullet(BaseModel):
    text: str
    issues: list[str]


class SemanticMatch(BaseModel):
    requirement: str
    best_resume_line: str
    similarity: float


class ATSReport(BaseModel):
    report_id: str
    resume_id: str
    jd_id: str
    created_at: str
    total_score: int
    components: list[ComponentScore]
    missing_skills: list[MissingSkill] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    missing_certifications: list[str] = Field(default_factory=list)
    weak_bullets: list[WeakBullet] = Field(default_factory=list)
    semantic_matches: list[SemanticMatch] = Field(default_factory=list)
    semantic_used: bool = False
    improvement_tips: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = DISCLAIMER