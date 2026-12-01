"""The exact JSON shape every later phase can rely on."""

from pydantic import BaseModel, Field


class Contact(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None


class Entry(BaseModel):
    """One education / experience / project item."""

    header: str
    dates: str | None = None
    details: list[str] = Field(default_factory=list)


class ParsedResume(BaseModel):
    resume_id: str
    filename: str
    contact: Contact
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    education: list[Entry] = Field(default_factory=list)
    experience: list[Entry] = Field(default_factory=list)
    projects: list[Entry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    sections_found: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_text: str = ""