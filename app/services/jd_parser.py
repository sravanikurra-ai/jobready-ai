"""Turn a pasted job description into structured data.

Rule-based + a curated skills dictionary: it only reports skills that are
literally written in the JD, so it cannot invent requirements.
"""

import re

from app.schemas.jd import ExperienceRequirement, ParsedJD, SkillHit
from app.services.keyword_extractor import extract_keywords
from app.services.resume_parser import BULLET_RE
from app.services.skill_taxonomy import find_skills
from app.services.text_cleaning import clean_text

# ---------- section headings ----------
SECTION_ALIASES: dict[str, list[str]] = {
    "about": [
        "about us", "about the company", "who we are", "company overview", "our company",
    ],
    "overview": [
        "overview", "job description", "job summary", "about the role", "role overview",
        "the role", "position summary", "summary",
    ],
    "responsibilities": [
        "responsibilities", "key responsibilities", "your responsibilities", "duties",
        "roles and responsibilities", "role and responsibilities", "job responsibilities",
        "what you will do", "what youll do", "day to day",
    ],
    "required": [
        "requirements", "required qualifications", "qualifications", "must have",
        "required skills", "minimum qualifications", "basic qualifications",
        "skills required", "what we are looking for", "what youll need", "what you need",
        "who you are", "skills", "technical skills", "key skills", "required",
        "skills and qualifications", "eligibility",
    ],
    "preferred": [
        "preferred qualifications", "preferred skills", "nice to have", "nice to haves",
        "good to have", "bonus", "bonus points", "preferred", "desired skills",
        "desirable", "additional skills", "plus points", "what would be a plus",
    ],
    "education": ["education", "educational qualifications", "education requirements"],
    "benefits": [
        "benefits", "perks", "perks and benefits", "what we offer", "why join us",
        "compensation", "compensation and benefits",
    ],
}
ALIAS_TO_SECTION = {a: key for key, aliases in SECTION_ALIASES.items() for a in aliases}

# Company marketing and perks are not requirements for the candidate
IGNORED_SECTIONS = {"about", "benefits"}

# ---------- wording cues ----------
PREFERRED_CUE_RE = re.compile(
    r"\b(?:preferred|nice[- ]to[- ]have|good to have|a plus|bonus|desirable|desired|"
    r"an advantage|added advantage|an asset)\b",
    re.IGNORECASE,
)
REQUIRED_CUE_RE = re.compile(
    r"\b(?:must|required|requirements?|mandatory|essential|proficien(?:t|cy)|strong|"
    r"hands-on|expert(?:ise)?)\b",
    re.IGNORECASE,
)
RANK = {"required": 0, "preferred": 1, "mentioned": 2}
RANK_NAMES = ["required", "preferred", "mentioned"]

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")

# ---------- experience, education, title, seniority ----------
EXPERIENCE_WORD_RE = re.compile(r"\b(?:experience|exp)\b", re.IGNORECASE)
YEARS_RANGE_RE = re.compile(
    r"(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE
)
YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)

EDU_RE = re.compile(
    r"\b(?:bachelor['’]?s?|master['’]?s?|b\.?tech|m\.?tech|b\.e|m\.e|b\.?sc|m\.?sc|"
    r"bca|mca|mba|ph\.?d|degree|diploma)\b",
    re.IGNORECASE,
)

TITLE_LABEL_RE = re.compile(r"^(?:job title|title|role|position)\s*[:\-]\s*(.{3,80})$", re.IGNORECASE)
TITLE_WORDS_RE = re.compile(
    r"\b(?:engineer|developer|analyst|intern|internship|scientist|manager|designer|"
    r"consultant|specialist|associate|architect|tester|administrator|trainee|"
    r"programmer|executive|officer)\b",
    re.IGNORECASE,
)
HIRING_RE = re.compile(
    r"\b(?:seek(?:ing)?|hiring|looking for)\s+(?:a|an)\s+((?:[A-Z][\w+#.\-/]*\s?){1,5})"
)

SENIORITY_PATTERNS = [
    ("intern", re.compile(r"\b(?:intern|interns|internship|trainee)\b", re.IGNORECASE)),
    ("lead", re.compile(r"\b(?:lead|principal|staff|head|manager|director)\b", re.IGNORECASE)),
    ("senior", re.compile(r"\b(?:senior|sr)\b", re.IGNORECASE)),
    ("entry", re.compile(r"\b(?:junior|jr|fresher|graduate|associate)\b", re.IGNORECASE)),
    ("mid", re.compile(r"\b(?:mid[- ]level|intermediate)\b", re.IGNORECASE)),
]
ENTRY_TEXT_RE = re.compile(
    r"\b(?:freshers?|entry[- ]level|new grads?|recent graduates?)\b", re.IGNORECASE
)

Tagged = list[tuple[str | None, str]]


# ---------- sections ----------
def _normalize_heading(line: str) -> str:
    s = re.sub(r"['’]", "", line.lower())
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


HEADING_HINTS = [
    ("preferred", re.compile(r"\b(?:preferred|nice to have|good to have|bonus)\b")),
    ("required", re.compile(r"\b(?:required|requirements?|qualifications|must have|eligibility)\b")),
    ("responsibilities", re.compile(r"\b(?:responsibilities|duties|what you will do)\b")),
    ("benefits", re.compile(r"\b(?:benefits|perks|what we offer)\b")),
]


def _heading_key(line: str) -> str | None:
    if len(line) > 50:
        return None
    norm = _normalize_heading(line)
    key = ALIAS_TO_SECTION.get(norm)
    if key:
        return key
    # Fallback: a short line that looks like a heading (no bullet, no sentence
    # punctuation, nothing after a colon) containing a telltale word.
    looks_like_heading = (
        len(norm.split()) <= 6
        and not BULLET_RE.match(line)
        and not line.rstrip().endswith((".", ",", ";"))
        and not re.search(r":\s*\S", line)
    )
    if looks_like_heading:
        for section, pattern in HEADING_HINTS:
            if pattern.search(norm):
                return section
    return None


def split_jd_lines(text: str) -> tuple[Tagged, list[str]]:
    """Return ([(section or None, line), ...], section keys found)."""
    tagged: Tagged = []
    found: list[str] = []
    current: str | None = None
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        key = _heading_key(line)
        if key:
            current = key
            if key not in found:
                found.append(key)
        else:
            tagged.append((current, line))
    return tagged, found


def _segments(line: str) -> list[str]:
    """Split a line into sentences so one cue ('a plus') affects only its own sentence."""
    text = BULLET_RE.sub("", line).strip()
    return [p.strip() for p in SENTENCE_SPLIT_RE.split(text) if p.strip()]


# ---------- skills ----------
def classify(segment: str, section: str | None) -> str:
    """Wording beats section: 'X is a plus' is preferred even inside Requirements."""
    if PREFERRED_CUE_RE.search(segment) or section == "preferred":
        return "preferred"
    if section == "required" or REQUIRED_CUE_RE.search(segment):
        return "required"
    return "mentioned"


def _sort_key(item: tuple[str, dict]) -> tuple[int, int, int]:
    _, hit = item
    return hit["rank"], -hit["mentions"], hit["order"]


def extract_skill_hits(tagged: Tagged) -> list[SkillHit]:
    hits: dict[str, dict] = {}
    for section, line in tagged:
        if section in IGNORED_SECTIONS:
            continue
        for segment in _segments(line):
            rank = RANK[classify(segment, section)]
            for name, category in find_skills(segment):
                hit = hits.get(name)
                if hit is None:
                    hits[name] = {
                        "category": category,
                        "rank": rank,
                        "mentions": 1,
                        "evidence": segment,
                        "order": len(hits),
                    }
                else:
                    hit["mentions"] += 1
                    if rank < hit["rank"]:  # strongest label wins
                        hit["rank"] = rank
                        hit["evidence"] = segment
    return [
        SkillHit(
            name=name,
            category=hit["category"],
            importance=RANK_NAMES[hit["rank"]],
            mentions=hit["mentions"],
            evidence=hit["evidence"][:160],
        )
        for name, hit in sorted(hits.items(), key=_sort_key)
    ]


# ---------- other fields ----------
def extract_experience(tagged: Tagged) -> ExperienceRequirement | None:
    """First 'N years' / 'N-M years' found on a line that mentions experience."""
    for section, line in tagged:
        if section in IGNORED_SECTIONS or not EXPERIENCE_WORD_RE.search(line):
            continue
        m = YEARS_RANGE_RE.search(line)
        if m and int(m.group(1)) <= int(m.group(2)):
            return ExperienceRequirement(
                min_years=int(m.group(1)), max_years=int(m.group(2)), text=m.group(0).strip()
            )
        m = YEARS_RE.search(line)
        if m:
            return ExperienceRequirement(min_years=int(m.group(1)), text=m.group(0).strip())
    return None


def extract_education(tagged: Tagged) -> list[str]:
    found: list[str] = []
    for section, line in tagged:
        if section in IGNORED_SECTIONS:
            continue
        if section == "education" or EDU_RE.search(line):
            text = BULLET_RE.sub("", line)[:200]
            if text not in found:
                found.append(text)
    return found[:5]


def extract_responsibilities(tagged: Tagged) -> list[str]:
    items: list[str] = []
    for section, line in tagged:
        if section != "responsibilities":
            continue
        text = BULLET_RE.sub("", line)[:300]
        # short, bullet-less, no full stop = a sub-heading, not a responsibility
        is_subheading = (
            not BULLET_RE.match(line)
            and len(text.split()) <= 6
            and not text.endswith((".", "!", ";"))
        )
        if not is_subheading:
            items.append(text)
    return items[:15]


def extract_title(tagged: Tagged, provided: str | None) -> str | None:
    if provided and provided.strip():
        return provided.strip()
    candidates = [line for section, line in tagged if section in (None, "overview")][:5]
    for line in candidates:
        m = TITLE_LABEL_RE.match(line)
        if m:
            return m.group(1).strip()
    for line in candidates:
        short = len(line) <= 80 and len(line.split()) <= 10
        if short and TITLE_WORDS_RE.search(line) and not line.endswith("."):
            return line
    # Title written inside a sentence: "We seek a Junior AI Engineer with ..."
    head = " ".join(line for _, line in tagged[:15])
    m = HIRING_RE.search(head)
    if m and TITLE_WORDS_RE.search(m.group(1)):
        return m.group(1).strip()
    return None


def detect_seniority(title: str | None, text: str, min_years: int | None) -> str | None:
    if title:
        for label, pattern in SENIORITY_PATTERNS:
            if pattern.search(title):
                return label
    if ENTRY_TEXT_RE.search(text):
        return "entry"
    if min_years is None:
        return None
    if min_years <= 1:
        return "entry"
    if min_years <= 4:
        return "mid"
    return "senior"


# ---------- main entry point ----------
def parse_jd_text(raw_text: str, jd_id: str, title: str | None = None) -> ParsedJD:
    text = clean_text(raw_text)
    tagged, sections_found = split_jd_lines(text)

    skills = extract_skill_hits(tagged)
    experience = extract_experience(tagged)
    resolved_title = extract_title(tagged, title)
    seniority = detect_seniority(
        resolved_title, text, experience.min_years if experience else None
    )

    body = "\n".join(BULLET_RE.sub("", ln) for sec, ln in tagged if sec not in IGNORED_SECTIONS)
    keywords = extract_keywords(body, {s.name.lower() for s in skills})

    warnings: list[str] = []
    if not skills:
        warnings.append(
            "No known skills detected. The skills list is a starter list; "
            "you can extend app/resources/skills.json."
        )
    if "required" not in sections_found and "preferred" not in sections_found:
        warnings.append(
            "No 'Requirements' or 'Nice to have' headings found, so skills are labelled "
            "only by wording such as 'must' or 'a plus'."
        )
    if experience is None:
        warnings.append("No years-of-experience requirement found.")
    if keywords is None:
        warnings.append(
            "spaCy model 'en_core_web_sm' is not installed, so extra keyword "
            "extraction was skipped."
        )

    return ParsedJD(
        jd_id=jd_id,
        title=resolved_title,
        seniority=seniority,
        experience=experience,
        skills=skills,
        education_requirements=extract_education(tagged),
        responsibilities=extract_responsibilities(tagged),
        keywords=keywords or [],
        sections_found=sections_found,
        warnings=warnings,
        raw_text=text,
    )