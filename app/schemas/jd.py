"""The exact JSON shape for a parsed job description."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Importance = Literal["required", "preferred", "mentioned"]


class JDRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=50, max_length=20000, description="Pasted job description")
    title: str | None = Field(default=None, max_length=120)


class SkillHit(BaseModel):
    name: str
    category: str
    importance: Importance
    mentions: int
    evidence: str  # the sentence the skill was found in


class ExperienceRequirement(BaseModel):
    min_years: int | None = None
    max_years: int | None = None
    text: str


class ParsedJD(BaseModel):
    jd_id: str
    title: str | None = None
    seniority: str | None = None
    experience: ExperienceRequirement | None = None
    skills: list[SkillHit] = Field(default_factory=list)
    education_requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)  # unverified candidates (spaCy)
    sections_found: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_text: str = ""