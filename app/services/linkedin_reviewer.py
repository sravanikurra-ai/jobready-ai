"""LinkedIn profile review: transparent rule-based section scores + keyword gaps.

Every section is a list of small checks. A check has a relative weight and a result from
0 to 1; the section's points are the weighted result scaled to the section maximum.
The weights are our own design choices, not LinkedIn's (its algorithm is not public).
"""

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from app.llm.gateway import LLMError
from app.schemas.jd import ParsedJD
from app.schemas.linkedin import (
    ImprovedProfile,
    KeywordSuggestions,
    LinkedInRequest,
    LinkedInReview,
    SectionCheck,
    SectionScore,
)
from app.schemas.resume import ParsedResume
from app.services.ats_scorer import find_weak_bullets
from app.services.ats_text import has_measurable_impact, starts_with_action_verb
from app.services.jd_parser import TITLE_WORDS_RE
from app.services.linkedin_improver import improve_profile
from app.services.resume_parser import BULLET_RE, parse_skills
from app.services.skill_taxonomy import find_skills

logger = logging.getLogger("jobready.linkedin")

SECTION_MAX = {"headline": 20, "about": 30, "experience": 25, "skills": 15, "projects": 10}
SECTION_LABELS = {
    "headline": "Headline",
    "about": "About",
    "experience": "Experience",
    "skills": "Skills",
    "projects": "Projects",
}
NOT_KEYWORDS = {"soft", "certification"}
SENIORITY_TOKENS = {"junior", "senior", "sr", "jr", "lead", "associate", "entry", "level"}
STRONG_VERB_TARGET = 0.7
IMPACT_TARGET = 0.5
KEYWORD_COVERAGE_TARGET = 0.5

FILLER_RE = re.compile(
    r"\b(?:passionate|hard[- ]?working|team player|go[- ]getter|results[- ]driven|"
    r"detail[- ]oriented|self[- ]motivated|dynamic|enthusiastic|quick learner)\b",
    re.IGNORECASE,
)
CTA_RE = re.compile(r"@|\b(?:reach|contact|connect|email|message)\b", re.IGNORECASE)
LINK_RE = re.compile(r"https?://|\bgithub\.com|\bgitlab\.com", re.IGNORECASE)
DATE_TAIL_RE = re.compile(r"(?:19|20)\d{2}\s*$|\b(?:present|current)\s*$", re.IGNORECASE)
WORD_RE = re.compile(r"[a-z][a-z+#]*")
SECTION_HEADS = {"headline", "about", "experience", "skills", "projects"}

TIPS = {
    "headline": (
        "Use a headline like 'Role | 2-3 real skills | focus' and avoid filler words."
    ),
    "about": (
        "Open with who you are and the role you want, name real tools, add one true number, "
        "and end with how to reach you."
    ),
    "experience": (
        "Start each line with an action verb and add real numbers (see weak_lines)."
    ),
    "skills": "List 10 or more skills you really have, with the ones the job asks for first.",
    "projects": "Describe 2 or more projects with the tools used, a link and one real result.",
}
PRIVACY_WARNING = (
    "Your pasted profile text (and resume highlights, without name or contact details) was "
    "sent to the LLM provider to write the drafts."
)


@dataclass
class _Check:
    label: str
    weight: float
    fraction: float  # 0..1
    note: str


@dataclass
class KeywordPlan:
    ordered: list[str]  # required first, then preferred, then the rest
    required: set[str]


# ---------- small helpers ----------
def _skill_names(text: str) -> set[str]:
    return {name for name, category in find_skills(text) if category not in NOT_KEYWORDS}


def _role_tokens(role: str | None) -> set[str]:
    if not role:
        return set()
    tokens = WORD_RE.findall(role.lower())
    return {t for t in tokens if len(t) >= 2 and t not in SENIORITY_TOKENS}


def _build(key: str, checks: list[_Check], summary: str) -> SectionScore:
    possible = sum(c.weight for c in checks)
    scale = SECTION_MAX[key] / possible
    results: list[SectionCheck] = []
    earned = 0.0
    for check in checks:
        fraction = min(1.0, max(0.0, check.fraction))
        earned += check.weight * scale * fraction
        status = "good" if fraction >= 0.99 else ("partial" if fraction > 0 else "missing")
        results.append(
            SectionCheck(
                label=check.label,
                status=status,
                points=round(check.weight * scale * fraction, 1),
                max_points=round(check.weight * scale, 1),
                note=check.note,
            )
        )
    return SectionScore(
        key=key,
        label=SECTION_LABELS[key],
        provided=True,
        max_points=SECTION_MAX[key],
        points=round(earned, 1),
        summary=summary,
        checks=results,
    )


def _not_provided(key: str) -> SectionScore:
    return SectionScore(
        key=key,
        label=SECTION_LABELS[key],
        provided=False,
        max_points=SECTION_MAX[key],
        points=0.0,
        summary="Not pasted, so this section is not scored.",
    )


def _filler_check(text: str) -> _Check:
    found = sorted({m.group(0).lower() for m in FILLER_RE.finditer(text)})
    if found:
        return _Check("Avoids filler words", 4, 0.0, "Filler found: " + ", ".join(found))
    return _Check("Avoids filler words", 4, 1.0, "No empty buzzwords found.")


def _content_lines(text: str) -> list[str]:
    """Achievement lines: skip short lines and 'Role | Company | dates' header lines."""
    lines: list[str] = []
    for raw in text.splitlines():
        line = BULLET_RE.sub("", raw).strip()
        if len(line.split()) < 4:
            continue
        if "|" in line and DATE_TAIL_RE.search(line):
            continue
        lines.append(line)
    return lines


def _count_entries(text: str) -> int:
    blocks = [b for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    if len(blocks) > 1:
        return len(blocks)
    titles = [ln for ln in text.splitlines() if ln.strip() and not BULLET_RE.match(ln)]
    return max(1, len(titles))


# ---------- the five sections ----------
def score_headline(text: str, role_tokens: set[str]) -> SectionScore:
    length = len(text)
    words = set(WORD_RE.findall(text.lower()))
    skills = _skill_names(text)

    if 30 <= length <= 220:
        length_check = _Check("Length", 6, 1.0, f"{length} characters (aim for 30-220).")
    elif length < 30:
        note = f"Only {length} characters. Add your role and your skills."
        length_check = _Check("Length", 6, length / 30, note)
    else:
        note = f"{length} characters. LinkedIn cuts headlines at 220."
        length_check = _Check("Length", 6, 0.0, note)

    if role_tokens:
        hit = role_tokens & words
        role_check = _Check(
            "Names the target role",
            5,
            len(hit) / len(role_tokens),
            f"Contains {len(hit)} of {len(role_tokens)} words of the target role.",
        )
    else:
        found = bool(TITLE_WORDS_RE.search(text))
        note = "Names a role." if found else "No role title found (such as Engineer or Analyst)."
        role_check = _Check("Names the target role", 5, 1.0 if found else 0.0, note)

    skills_check = _Check(
        "Mentions skills",
        6,
        min(1.0, len(skills) / 2),
        f"{len(skills)} recognised skill(s) (aim for 2 or more).",
    )
    filler = FILLER_RE.search(text)
    filler_check = _Check(
        "Avoids filler words",
        3,
        0.0 if filler else 1.0,
        f"Filler found: {filler.group(0)}" if filler else "No empty buzzwords found.",
    )
    return _build(
        "headline",
        [length_check, role_check, skills_check, filler_check],
        "Four checks: length, role, skills, filler words.",
    )


def score_about(text: str, role_tokens: set[str], keywords: list[str]) -> SectionScore:
    words = len(text.split())
    skills = _skill_names(text)
    opening = text[:220]  # roughly what shows before 'see more'

    if 80 <= words <= 400:
        length_frac = 1.0
    elif words < 80:
        length_frac = words / 80
    else:
        length_frac = max(0.0, 1 - (words - 400) / 300)
    opening_ok = bool(_skill_names(opening)) or bool(
        role_tokens & set(WORD_RE.findall(opening.lower()))
    )
    has_number = has_measurable_impact(text)
    cta = bool(CTA_RE.search(text))

    checks = [
        _Check("Length", 8, length_frac, f"{words} words (aim for 80-400)."),
        _Check(
            "Strong opening",
            5,
            1.0 if opening_ok else 0.0,
            "The first 220 characters show a skill or your target role."
            if opening_ok
            else "The first 220 characters (what readers see first) name no skill or role.",
        ),
        _Check(
            "Names real skills",
            6,
            min(1.0, len(skills) / 5),
            f"{len(skills)} recognised skill(s) (aim for 5 or more).",
        ),
        _Check(
            "Shows a number",
            4,
            1.0 if has_number else 0.0,
            "Contains a figure (years are not counted)."
            if has_number
            else "No number found. Add one TRUE figure such as users, size or time saved.",
        ),
        _Check(
            "Invites contact",
            3,
            1.0 if cta else 0.0,
            "Says how to reach you." if cta else "Add a line on how to contact or connect.",
        ),
        _filler_check(text),
    ]
    if keywords:
        hits = set(keywords) & skills
        checks.append(
            _Check(
                "Uses target-role keywords",
                4,
                min(1.0, len(hits) / 3),
                f"{len(hits)} of the job's keywords appear (aim for 3 or more).",
            )
        )
    return _build("about", checks, f"{len(checks)} checks on length, opening, proof and tone.")


def score_experience(text: str) -> tuple[SectionScore, list]:
    lines = _content_lines(text)
    skills = _skill_names(text)
    if lines:
        strong = sum(1 for ln in lines if starts_with_action_verb(ln))
        numbers = sum(1 for ln in lines if has_measurable_impact(ln))
        verb_frac = min(1.0, strong / len(lines) / STRONG_VERB_TARGET)
        number_frac = min(1.0, numbers / len(lines) / IMPACT_TARGET)
        verb_note = f"{strong} of {len(lines)} lines start with an action verb."
        number_note = f"{numbers} of {len(lines)} lines contain a number."
    else:
        verb_frac = number_frac = 0.0
        verb_note = number_note = "No achievement lines found (lines of 4+ words)."

    checks = [
        _Check(
            "Enough content",
            5,
            min(1.0, len(lines) / 3),
            f"{len(lines)} achievement line(s) found (aim for 3 or more).",
        ),
        _Check("Starts with action verbs", 8, verb_frac, verb_note),
        _Check("Shows numbers", 8, number_frac, number_note),
        _Check(
            "Names skills",
            4,
            min(1.0, len(skills) / 3),
            f"{len(skills)} recognised skill(s) (aim for 3 or more).",
        ),
    ]
    section = _build("experience", checks, "Four checks on content, verbs, numbers and skills.")
    return section, find_weak_bullets(lines)


def score_skills_section(text: str, plan: KeywordPlan | None) -> SectionScore:
    listed = parse_skills(text.splitlines())
    names = _skill_names(text)
    checks = [
        _Check(
            "Enough skills",
            3,
            min(1.0, len(listed) / 10),
            f"{len(listed)} skills listed (aim for 10 or more).",
        )
    ]
    if plan:
        covered = set(plan.ordered) & names
        coverage = len(covered) / len(plan.ordered)
        checks.append(
            _Check(
                "Covers target keywords",
                3,
                min(1.0, coverage / KEYWORD_COVERAGE_TARGET),
                f"{len(covered)} of {len(plan.ordered)} job keywords listed "
                f"(full marks at {KEYWORD_COVERAGE_TARGET:.0%}).",
            )
        )
        top = _skill_names(", ".join(listed[:3]))
        targets = plan.required or set(plan.ordered)
        checks.append(
            _Check(
                "Top skills match the job",
                2,
                1.0 if top & targets else 0.0,
                "Your first three listed skills include one the job asks for."
                if top & targets
                else "Put skills the job asks for in your first three.",
            )
        )
    return _build("skills", checks, f"{len(checks)} checks on count and job relevance.")


def score_projects(text: str) -> SectionScore:
    entries = _count_entries(text)
    skills = _skill_names(text)
    has_number = has_measurable_impact(text)
    has_link = bool(LINK_RE.search(text))
    checks = [
        _Check(
            "Number of projects",
            3,
            min(1.0, entries / 2),
            f"About {entries} project(s) (aim for 2 or more).",
        ),
        _Check(
            "Names tools",
            3,
            min(1.0, len(skills) / 2),
            f"{len(skills)} recognised tool(s) (aim for 2 or more).",
        ),
        _Check(
            "Shows a result",
            2,
            1.0 if has_number else 0.0,
            "Contains a figure." if has_number else "Add one TRUE result (users, size, speed).",
        ),
        _Check(
            "Includes a link",
            2,
            1.0 if has_link else 0.0,
            "Has a link." if has_link else "Add a GitHub or demo link.",
        ),
    ]
    return _build("projects", checks, "Four checks on count, tools, results and links.")


# ---------- keywords ----------
def build_keyword_plan(jd: ParsedJD | None, limit: int = 15) -> KeywordPlan | None:
    if jd is None:
        return None
    skills = [s for s in jd.skills if s.category not in NOT_KEYWORDS]
    if not skills:
        return None
    return KeywordPlan(
        ordered=[s.name for s in skills][:limit],
        required={s.name for s in skills if s.importance == "required"},
    )


def suggest_keywords(
    plan: KeywordPlan | None, profile_text: str, resume: ParsedResume | None
) -> KeywordSuggestions | None:
    if plan is None:
        return None
    in_profile_names = _skill_names(profile_text)
    resume_names = _skill_names(resume.raw_text) if resume else set()
    in_profile = [k for k in plan.ordered if k in in_profile_names]
    on_resume = [k for k in plan.ordered if k not in in_profile_names and k in resume_names]
    not_shown = [k for k in plan.ordered if k not in in_profile_names and k not in resume_names]
    if resume:
        note = (
            "'on_resume_not_in_profile' are skills your resume already shows, so adding them "
            "is honest. 'not_yet_shown' appear nowhere: add one only after you have really "
            "used it."
        )
    else:
        note = (
            "No resume was linked, so we cannot tell which missing keywords you already "
            "have. Add only the ones that are true for you."
        )
    return KeywordSuggestions(
        target_keywords=plan.ordered,
        in_profile=in_profile,
        on_resume_not_in_profile=on_resume,
        not_yet_shown=not_shown,
        note=note,
    )


# ---------- facts for the AI step ----------
def resume_facts(resume: ParsedResume) -> str:
    """Resume highlights only. No name, email, phone or links."""
    lines: list[str] = []
    if resume.summary:
        lines.append(resume.summary)
    if resume.skills:
        lines.append("Skills: " + ", ".join(resume.skills))
    for entry in [*resume.education, *resume.experience, *resume.projects]:
        lines.append(" ".join([entry.header, *entry.details]))
    return "\n".join(lines)


def build_facts(payload: LinkedInRequest, resume: ParsedResume | None) -> str:
    parts = [payload.headline, payload.about, payload.experience, payload.skills, payload.projects]
    if resume:
        parts.append(resume_facts(resume))
    return "\n".join(p for p in parts if p)


def split_profile_sections(text: str) -> dict[str, str]:
    """Split a text file with HEADLINE / ABOUT / EXPERIENCE / SKILLS / PROJECTS headings."""
    collected: dict[str, list[str]] = {key: [] for key in SECTION_HEADS}
    current: str | None = None
    for line in text.splitlines():
        key = line.strip().rstrip(":").strip().lower()
        if key in SECTION_HEADS:
            current = key
            continue
        if current:
            collected[current].append(line)
    return {key: "\n".join(lines).strip() for key, lines in collected.items()}


# ---------- main entry point ----------
def review_profile(
    payload: LinkedInRequest,
    jd: ParsedJD | None,
    resume: ParsedResume | None,
    use_llm: bool,
) -> LinkedInReview:
    role = payload.target_role or (jd.title if jd else None)
    role_tokens = _role_tokens(role)
    plan = build_keyword_plan(jd)
    keywords = plan.ordered if plan else []
    warnings: list[str] = []

    scored: dict[str, SectionScore | None] = {key: None for key in SECTION_MAX}
    weak_lines: list = []
    if payload.headline:
        scored["headline"] = score_headline(payload.headline, role_tokens)
    if payload.about:
        scored["about"] = score_about(payload.about, role_tokens, keywords)
    if payload.experience:
        scored["experience"], weak_lines = score_experience(payload.experience)
    if payload.skills:
        scored["skills"] = score_skills_section(payload.skills, plan)
    if payload.projects:
        scored["projects"] = score_projects(payload.projects)
    sections = [scored[key] or _not_provided(key) for key in SECTION_MAX]

    provided = [s for s in sections if s.provided]
    possible = sum(s.max_points for s in provided)
    total = round(100 * sum(s.points for s in provided) / possible)

    missing = [s.label for s in sections if not s.provided]
    if missing:
        warnings.append(
            "Not pasted, so left out of the score (the rest was rescaled to 100): "
            + ", ".join(missing)
            + ". A section you have not written yet is often your biggest win."
        )
    if jd is None:
        warnings.append(
            "No job description was linked (jd_id), so keyword checks were skipped."
        )
    elif plan is None:
        warnings.append("The job description has no recognised technical skills to compare.")

    pasted = [payload.headline, payload.about, payload.experience, payload.skills, payload.projects]
    all_text = "\n".join(pasted)
    suggestions = suggest_keywords(plan, all_text, resume)

    tips = [
        TIPS[s.key]
        for s in sorted(provided, key=lambda s: s.points - s.max_points)
        if s.max_points - s.points >= 2
    ]

    if use_llm:
        usable: list[str] = []
        if suggestions:
            usable = suggestions.in_profile + suggestions.on_resume_not_in_profile
        warnings.append(PRIVACY_WARNING)
        try:
            improved = improve_profile(build_facts(payload, resume), role, usable)
        except LLMError as exc:
            improved = ImprovedProfile(
                generated_by="none",
                note=f"AI drafts were unavailable ({exc}). The scores above do not need the AI.",
            )
    else:
        improved = ImprovedProfile(generated_by="none", note="AI drafts were turned off.")

    return LinkedInReview(
        review_id=uuid.uuid4().hex,
        resume_id=payload.resume_id,
        jd_id=payload.jd_id,
        target_role=role,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        total_score=total,
        sections=sections,
        keywords=suggestions,
        weak_lines=weak_lines,
        improved=improved,
        tips=tips,
        warnings=warnings,
    )