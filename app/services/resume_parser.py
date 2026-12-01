"""Turn raw resume text into structured data.

Rule-based on purpose: it can only return text that is really in the file,
so it can never invent experience. It is also free and instant.
"""

import re

from app.schemas.resume import Contact, Entry, ParsedResume
from app.services.text_cleaning import clean_text

# ---------- section headings ----------
SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "profile", "about", "about me",
                "objective", "career objective"],
    "education": ["education", "academic background", "academics",
                  "education and training", "qualifications"],
    "experience": ["experience", "work experience", "professional experience",
                   "employment", "internships", "internship experience", "work history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "skills": ["skills", "technical skills", "key skills", "core competencies",
               "skills and tools", "tools and technologies", "technical proficiency",
               "technical expertise", "tech stack", "core skills", "skills summary",
               "technologies", "areas of expertise", "technical competencies"],
    "certifications": ["certifications", "certificates", "licenses and certifications",
                       "courses", "training"],
    "achievements": ["achievements", "awards", "honors", "awards and achievements",
                     "accomplishments"],
}
_ALIAS_TO_KEY = {a: key for key, aliases in SECTION_ALIASES.items() for a in aliases}

# ---------- regexes ----------
BULLET_RE = re.compile(r"^\s*[•●▪■◦‣∙·*\-–—]\s+")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_\-%]+")
GITHUB_RE = re.compile(r"github\.com/([A-Za-z0-9][A-Za-z0-9\-]{0,38})")
PHONE_CANDIDATE_RE = re.compile(r"\+?\d[\d\s().\-]{8,16}\d")

_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\.?"
)
_DATE = rf"(?:{_MONTH}\s+)?(?:19|20)\d{{2}}"
DATE_RANGE_RE = re.compile(
    rf"{_DATE}\s*(?:-|–|—|to)\s*(?:{_DATE}|Present|Current|Now|Ongoing)", re.IGNORECASE
)

_DEGREE_TERMS = [
    r"b\.?\s?tech", r"m\.?\s?tech", r"b\.e", r"m\.e", r"b\.?\s?sc", r"m\.?\s?sc",
    "bca", "mca", "bba", "mba", r"b\.?\s?com", r"m\.?\s?com", "bachelor", "master",
    "diploma", r"ph\.?d", "doctorate", "intermediate", r"high school", "secondary",
    r"class\s+(?:xii|x|12|10)", r"(?:10|12)th", "ssc", "hsc", "cbse", "icse",
]
DEGREE_RE = re.compile(r"\b(?:" + "|".join(_DEGREE_TERMS) + r")\b", re.IGNORECASE)

NOT_A_NAME = {"resume", "curriculum", "vitae", "cv"}


# ---------- sections ----------
def _normalize_heading(line: str) -> str:
    s = line.lower().replace("&", " and ")
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _heading_key(line: str) -> str | None:
    if len(line) > 40:
        return None
    return _ALIAS_TO_KEY.get(_normalize_heading(line))


def split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Return (lines before the first heading, {section_key: lines})."""
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.split("\n"):
        if not line.strip():
            continue
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(key, [])
        elif current is None:
            header.append(line)
        else:
            sections[current].append(line)
    return header, sections


# ---------- contact ----------
def _first_match(pattern: re.Pattern, *haystacks: str) -> re.Match | None:
    for h in haystacks:
        m = pattern.search(h)
        if m:
            return m
    return None


def _extract_phone(lines: list[str]) -> str | None:
    for line in lines[:15]:
        for m in PHONE_CANDIDATE_RE.finditer(line):
            candidate = m.group(0).strip()
            if 10 <= len(re.sub(r"\D", "", candidate)) <= 13:
                return candidate
    return None


def _extract_name(lines: list[str]) -> str | None:
    for line in lines[:5]:
        lowered = line.lower()
        if EMAIL_RE.search(line) or re.search(r"\d", line):
            continue
        if any(x in lowered for x in ("http", "linkedin", "github")):
            continue
        words = line.split()
        if not 2 <= len(words) <= 4:
            continue
        if any(w.lower().strip(".") in NOT_A_NAME for w in words):
            continue
        if all(re.fullmatch(r"[A-Za-z.'\-]+", w) for w in words):
            return line.title() if line.isupper() else line
    return None


def extract_contact(text: str, links: list[str]) -> Contact:
    lines = text.split("\n")
    top = "\n".join(lines[:15])
    link_text = "\n".join(links)

    email_m = _first_match(EMAIL_RE, top, link_text, text)
    linkedin_m = _first_match(LINKEDIN_RE, link_text, top, text)
    github_m = _first_match(GITHUB_RE, link_text, top, text)

    linkedin = None
    if linkedin_m:
        linkedin = linkedin_m.group(0)
        if not linkedin.startswith("http"):
            linkedin = "https://" + linkedin

    return Contact(
        name=_extract_name(lines),
        email=email_m.group(0) if email_m else None,
        phone=_extract_phone(lines),
        linkedin=linkedin,
        github=f"https://github.com/{github_m.group(1)}" if github_m else None,
    )


# ---------- section parsers ----------
def _find_dates(text: str) -> str | None:
    m = DATE_RANGE_RE.search(text)
    return m.group(0) if m else None


def parse_skills(lines: list[str]) -> list[str]:
    seen: set[str] = set()
    skills: list[str] = []
    for line in lines:
        line = BULLET_RE.sub("", line)
        head, _, tail = line.partition(":")
        if tail and len(head) <= 30:  # drop a category label like "Languages:"
            line = tail
        # split on , ; | • but NOT on commas inside parentheses
        for part in re.split(r"[;|•·]|,(?![^()]*\))", line):
            skill = part.strip(" .\t")
            if skill and len(skill) <= 40 and skill.lower() not in seen:
                seen.add(skill.lower())
                skills.append(skill)
    return skills


def split_entries(lines: list[str]) -> list[Entry]:
    """Entry = 1-2 header lines followed by bullet lines.
    A non-bullet line after bullets starts a new entry."""
    entries: list[Entry] = []
    header_lines: list[str] = []
    details: list[str] = []

    def flush() -> None:
        nonlocal header_lines, details
        if header_lines or details:
            head, extra = header_lines[:2], header_lines[2:]
            entries.append(
                Entry(
                    header=" | ".join(head),
                    dates=_find_dates(" ".join(header_lines)),
                    details=extra + details,
                )
            )
        header_lines, details = [], []

    for line in lines:
        if BULLET_RE.match(line):
            details.append(BULLET_RE.sub("", line))
        elif details and line[:1].islower():
            details[-1] += " " + line  # a wrapped continuation of the previous bullet
        elif details:
            flush()
            header_lines = [line]
        else:
            header_lines.append(line)
    flush()
    return entries


def split_education(lines: list[str]) -> list[Entry]:
    """A new entry starts at a degree line once the current entry already has one."""
    blocks: list[list[str]] = []
    has_degree = False
    for line in lines:
        text = BULLET_RE.sub("", line)
        is_degree = bool(DEGREE_RE.search(text))
        if not blocks or (is_degree and has_degree):
            blocks.append([text])
            has_degree = is_degree
        else:
            blocks[-1].append(text)
            has_degree = has_degree or is_degree
    return [Entry(header=b[0], dates=_find_dates(" ".join(b)), details=b[1:]) for b in blocks]


def _plain_list(lines: list[str]) -> list[str]:
    return [BULLET_RE.sub("", line) for line in lines]


# ---------- main entry point ----------
def parse_resume_text(
    raw_text: str, links: list[str], resume_id: str, filename: str
) -> ParsedResume:
    text = clean_text(raw_text)
    _, sections = split_sections(text)
    contact = extract_contact(text, links)

    warnings: list[str] = []
    if len(text) < 200:
        warnings.append(
            "Very little text was extracted. If this is a scanned PDF, OCR is not supported yet."
        )
    if not contact.email:
        warnings.append("No email address found.")
    for key in ("education", "experience", "skills"):
        if key not in sections:
            warnings.append(f"No '{key}' section detected. Check the heading name.")

    return ParsedResume(
        resume_id=resume_id,
        filename=filename,
        contact=contact,
        summary=" ".join(sections["summary"]) if "summary" in sections else None,
        skills=parse_skills(sections.get("skills", [])),
        education=split_education(sections.get("education", [])),
        experience=split_entries(sections.get("experience", [])),
        projects=split_entries(sections.get("projects", [])),
        certifications=_plain_list(sections.get("certifications", [])),
        achievements=_plain_list(sections.get("achievements", [])),
        sections_found=list(sections.keys()),
        warnings=warnings,
        raw_text=text,
    )