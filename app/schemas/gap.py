"""JSON shapes for gap analysis, learning roadmaps and bullet rewrites."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Importance = Literal["required", "preferred", "mentioned"]

ROADMAP_DISCLAIMER = (
    "Steps, time estimates and mini projects are guidance (AI-written or generic templates), "
    "not facts about any employer. Resource links come from a live web search and are checked "
    "automatically, but pages change and some sites charge for certificates. Always open a "
    "link and confirm it is free and current before you rely on it."
)


class GapRequest(BaseModel):
    resume_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    jd_id: str = Field(pattern=r"^[0-9a-f]{32}$")


class RoadmapRequest(GapRequest):
    max_items: int = Field(default=5, ge=1, le=10)
    only_skills: list[str] | None = Field(default=None, max_length=10)
    use_llm: bool = True
    verify_links: bool = True


class Gap(BaseModel):
    skill: str
    category: str
    importance: Importance
    kind: Literal["missing", "unproven"]
    priority: int  # 1 = work on this first
    reason: str


class GapReport(BaseModel):
    resume_id: str
    jd_id: str
    gaps: list[Gap] = Field(default_factory=list)
    ignored_soft_skills: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ResourceLink(BaseModel):
    title: str
    url: str
    domain: str
    kind: Literal["docs", "course", "tutorial", "other"]
    trusted: bool
    status: Literal["ok", "unverified"]
    note: str | None = None


class MiniProject(BaseModel):
    title: str
    description: str
    done_when: list[str] = Field(default_factory=list)


class RoadmapItem(BaseModel):
    skill: str
    kind: Literal["missing", "unproven"]
    importance: Importance
    why: str
    estimated_hours: int  # an estimate, not a promise
    steps: list[str]
    mini_project: MiniProject
    resources: list[ResourceLink] = Field(default_factory=list)
    generated_by: Literal["ai", "template"]
    status: Literal["todo", "done"] = "todo"


class Roadmap(BaseModel):
    roadmap_id: str
    resume_id: str
    jd_id: str
    created_at: str
    items: list[RoadmapItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = ROADMAP_DISCLAIMER


class RewriteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    bullet: str = Field(min_length=8, max_length=400)
    jd_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class RewriteResult(BaseModel):
    original: str
    status: Literal["accepted", "rejected"]
    suggestion: str | None = None
    questions: list[str] = Field(default_factory=list)  # what only YOU can supply
    problems: list[str] = Field(default_factory=list)
    note: str