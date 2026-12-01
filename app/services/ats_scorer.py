"""ATS score estimate = six transparent parts that add up to 100 points.

Every part returns its points, its maximum and a plain-language explanation,
so the user can see exactly how the number was produced. The weights and
thresholds are our own design choices (constants below), not an industry standard.
"""

import uuid
from collections import Counter
from datetime import UTC, datetime

from app.schemas.ats import (
    ATSReport,
    ComponentScore,
    MissingSkill,
    SemanticMatch,
    WeakBullet,
)
from app.schemas.jd import ParsedJD
from app.schemas.resume import Entry, ParsedResume
from app.services.ats_text import (
    IGNORED_STEMS,
    IGNORED_TERMS,
    collect_bullets,
    has_measurable_impact,
    starts_with_action_verb,
    stem,
    tokenize,
    weak_start,
)
from app.services.jd_parser import IGNORED_SECTIONS, split_jd_lines
from app.services.semantic_matcher import best_matches
from app.services.skill_taxonomy import find_skills

WEIGHTS = {
    "skills": 30,
    "keywords": 20,
    "sections": 15,
    "formatting": 10,
    "action_verbs": 10,
    "impact": 15,
}
LABELS = {
    "skills": "Skills match",
    "keywords": "Keyword match",
    "sections": "Section completeness",
    "formatting": "Formatting",
    "action_verbs": "Action verbs",
    "impact": "Measurable impact",
}

SKILL_WEIGHT = {"required": 3.0, "preferred": 1.5, "mentioned": 1.0}
NOT_SCORED_CATEGORIES = {"soft", "certification"}
LISTED_ONLY_CREDIT = 0.7  # skill appears only in a list, not in a project or job
EXACT_SHARE = 0.6  # keyword part = 60% exact words + 40% meaning (when semantic is on)
SIM_LOW, SIM_HIGH = 0.25, 0.55  # similarity mapped to 0..1 credit
STRONG_VERB_TARGET = 0.7  # 70% of bullets starting with an action verb = full marks
IMPACT_TARGET = 0.5  # 50% of bullets with a number = full marks

TIPS = {
    "skills": (
        "Only if you genuinely have them, add the missing required skills, and show each "
        "one inside a project or job bullet, not just in the skills list."
    ),
    "keywords": (
        "Use the JD's own wording where it truthfully describes your work "
        "(see missing_keywords)."
    ),
    "sections": "Add the missing sections or contact details listed in missing_sections.",
    "formatting": "Aim for roughly 250-900 words, dated entries and 4+ clear bullet points.",
    "action_verbs": "Start each bullet with a strong verb such as Built, Designed or Reduced.",
    "impact": (
        "Add real numbers to bullets (users, %, time saved, data size). "
        "Only use figures that are true."
    ),
}


def _component(
    key: str,
    points: float,
    summary: str,
    details: list[str] | None = None,
    applicable: bool = True,
) -> ComponentScore:
    return ComponentScore(
        key=key,
        label=LABELS[key],
        max_points=WEIGHTS[key],
        points=round(points, 1) if applicable else 0.0,
        applicable=applicable,
        summary=summary,
        details=details or [],
    )


def _entry_text(entries: list[Entry]) -> str:
    return "\n".join(" ".join([e.header, *e.details]) for e in entries)


# ---------------- 1. skills ----------------
def score_skills(
    resume: ParsedResume, jd: ParsedJD
) -> tuple[ComponentScore, list[MissingSkill], list[str]]:
    listed = {name for name, _ in find_skills(resume.raw_text)}
    missing_certs = [
        s.name for s in jd.skills if s.category == "certification" and s.name not in listed
    ]
    scorable = [s for s in jd.skills if s.category not in NOT_SCORED_CATEGORIES]
    if not scorable:
        comp = _component(
            "skills", 0, "No technical skills were detected in the job description, "
            "so this part is not scored.", applicable=False,
        )
        return comp, [], missing_certs

    shown = {name for name, _ in find_skills(_entry_text(resume.experience + resume.projects))}
    earned = total = 0.0
    counts = {key: [0, 0] for key in SKILL_WEIGHT}  # importance -> [found, total]
    missing: list[MissingSkill] = []
    listed_only: list[str] = []

    for skill in scorable:
        weight = SKILL_WEIGHT[skill.importance]
        total += weight
        counts[skill.importance][1] += 1
        if skill.name in shown:
            credit = 1.0
        elif skill.name in listed:
            credit = LISTED_ONLY_CREDIT
            listed_only.append(skill.name)
        else:
            credit = 0.0
            missing.append(
                MissingSkill(name=skill.name, category=skill.category, importance=skill.importance)
            )
        if credit:
            counts[skill.importance][0] += 1
        earned += weight * credit

    details = [
        f"{importance.capitalize()} skills found: {found}/{count}"
        for importance, (found, count) in counts.items()
        if count
    ]
    if listed_only:
        details.append(
            "Listed but not shown in any project or job (counted at 70%): "
            + ", ".join(listed_only)
        )
    soft = [s.name for s in jd.skills if s.category == "soft"]
    if soft:
        details.append("Soft skills in the JD (not scored): " + ", ".join(soft))

    points = WEIGHTS["skills"] * earned / total
    summary = (
        "Required skills count 3x, preferred 1.5x, others 1x. Shown in a project/job = full "
        "credit, only listed = 70%."
    )
    return _component("skills", points, summary, details), missing, missing_certs


# ---------------- 2. keywords (exact + semantic) ----------------
def jd_terms(jd: ParsedJD, limit: int = 20) -> list[str]:
    """Important JD words that are NOT already counted as skills."""
    tagged, _ = split_jd_lines(jd.raw_text)
    skill_stems = {stem(t) for s in jd.skills for t in tokenize(s.name)}
    counts: Counter[str] = Counter()
    display: dict[str, str] = {}
    for section, line in tagged:
        if section in IGNORED_SECTIONS:
            continue
        for token in tokenize(line):
            key = stem(token)
            if token in IGNORED_TERMS or key in IGNORED_STEMS or key in skill_stems:
                continue
            counts[key] += 1
            display.setdefault(key, token)
    return [display[key] for key, _ in counts.most_common(limit)]


def _similarity_credit(similarity: float) -> float:
    return min(1.0, max(0.0, (similarity - SIM_LOW) / (SIM_HIGH - SIM_LOW)))


def score_keywords(
    resume: ParsedResume, jd: ParsedJD, use_semantic: bool
) -> tuple[ComponentScore, list[str], list[SemanticMatch], list[str]]:
    warnings: list[str] = []
    terms = jd_terms(jd)
    resume_stems = {stem(t) for t in tokenize(resume.raw_text)}
    found = [t for t in terms if stem(t) in resume_stems]
    missing = [t for t in terms if stem(t) not in resume_stems]
    exact = len(found) / len(terms) if terms else None

    matches: list[SemanticMatch] = []
    semantic: float | None = None
    if use_semantic:
        requirements = jd.responsibilities[:10] or list(
            dict.fromkeys(s.evidence for s in jd.skills if s.importance == "required")
        )[:10]
        lines = collect_bullets(resume)
        if requirements and lines:
            raw = best_matches(requirements, lines)
            if raw is None:
                warnings.append(
                    "Semantic matching was skipped (chromadb not installed, or its model "
                    "could not be loaded). The keyword part uses exact words only."
                )
            else:
                matches = [
                    SemanticMatch(
                        requirement=m.requirement,
                        best_resume_line=m.resume_line,
                        similarity=m.similarity,
                    )
                    for m in raw
                ]
                semantic = sum(_similarity_credit(m.similarity) for m in raw) / len(raw)

    if exact is None and semantic is None:
        comp = _component(
            "keywords", 0, "Not enough text in the job description or resume to compare, "
            "so this part is not scored.", applicable=False,
        )
        return comp, [], matches, warnings

    if semantic is None:
        fraction, summary = exact, "Share of the JD's important words found in the resume."
    elif exact is None:
        fraction, summary = semantic, "Closeness in meaning between JD duties and your bullets."
    else:
        fraction = EXACT_SHARE * exact + (1 - EXACT_SHARE) * semantic
        summary = "60% exact word coverage + 40% closeness in meaning (semantic)."

    details = []
    if exact is not None:
        details.append(f"Exact keywords found: {len(found)}/{len(terms)}")
    if semantic is not None:
        details.append(f"Semantic coverage of JD responsibilities: {semantic:.0%}")
    if missing:
        details.append("Not found: " + ", ".join(missing[:10]))
    points = WEIGHTS["keywords"] * fraction
    return _component("keywords", points, summary, details), missing, matches, warnings


# ---------------- 3. sections ----------------
def score_sections(resume: ParsedResume) -> tuple[ComponentScore, list[str]]:
    c = resume.contact
    checks = [
        ("Email address", 1.5, 1.5 if c.email else 0.0),
        ("Phone number", 1.5, 1.5 if c.phone else 0.0),
        ("LinkedIn or GitHub link", 1.0, 1.0 if (c.linkedin or c.github) else 0.0),
        ("Education section", 3.0, 3.0 if resume.education else 0.0),
        ("Skills section", 3.0, 3.0 if resume.skills else 0.0),
        (
            "Experience or projects section",
            4.0,
            4.0 if resume.experience else (3.0 if resume.projects else 0.0),
        ),
        ("Summary", 1.0, 1.0 if resume.summary else 0.0),
    ]
    details = [
        f"{'OK' if got == mx else 'PARTIAL' if got else 'MISSING'}: {label} ({got:g}/{mx:g})"
        for label, mx, got in checks
    ]
    missing = [label for label, _, got in checks if got == 0]
    points = sum(got for _, _, got in checks)
    summary = "Points for contact details and the standard sections recruiters look for."
    return _component("sections", points, summary, details), missing


# ---------------- 4. formatting ----------------
def score_formatting(resume: ParsedResume) -> ComponentScore:
    words = len(resume.raw_text.split())
    bullets = collect_bullets(resume)
    entries = [*resume.experience, *resume.education]

    if 250 <= words <= 900:
        length = 1.0
    elif words < 250:
        length = words / 250
    else:
        length = max(0.0, 1 - (words - 900) / 600)
    dates = sum(1 for e in entries if e.dates) / len(entries) if entries else 0.0
    bullet_count = min(1.0, len(bullets) / 4)
    good_len = (
        sum(1 for b in bullets if 6 <= len(b.split()) <= 35) / len(bullets) if bullets else 0.0
    )
    headings = min(1.0, len(resume.sections_found) / 4)

    parts = [
        ("Length", length, f"{words} words (aim for roughly 250-900)"),
        ("Dates on entries", dates, "share of jobs/education entries with a date range"),
        ("Bullet points", bullet_count, f"{len(bullets)} found (aim for 4 or more)"),
        ("Bullet length", good_len, "share of bullets between 6 and 35 words"),
        ("Standard headings", headings, f"{len(resume.sections_found)} recognised (aim for 4+)"),
    ]
    details = [f"{label}: {frac * 2:.1f}/2 - {note}" for label, frac, note in parts]
    points = sum(frac for _, frac, _ in parts) * 2
    summary = "Five checks worth 2 points each. Visual layout (columns, tables) is not inspected."
    return _component("formatting", points, summary, details)


# ---------------- 5 & 6. action verbs, impact ----------------
def score_action_verbs(bullets: list[str]) -> ComponentScore:
    if not bullets:
        return _component("action_verbs", 0, "No bullet points found under experience or projects.")
    strong = sum(1 for b in bullets if starts_with_action_verb(b))
    points = WEIGHTS["action_verbs"] * min(1.0, strong / len(bullets) / STRONG_VERB_TARGET)
    summary = (
        f"{strong} of {len(bullets)} bullets start with a recognised action verb "
        f"(full marks at {STRONG_VERB_TARGET:.0%} or more)."
    )
    return _component("action_verbs", points, summary)


def score_impact(bullets: list[str]) -> ComponentScore:
    if not bullets:
        return _component("impact", 0, "No bullet points found under experience or projects.")
    with_numbers = sum(1 for b in bullets if has_measurable_impact(b))
    points = WEIGHTS["impact"] * min(1.0, with_numbers / len(bullets) / IMPACT_TARGET)
    summary = (
        f"{with_numbers} of {len(bullets)} bullets contain a number "
        f"(full marks at {IMPACT_TARGET:.0%} or more). Years are not counted."
    )
    return _component("impact", points, summary)


def find_weak_bullets(bullets: list[str]) -> list[WeakBullet]:
    """Detect weak bullets. We never rewrite or invent anything here."""
    found: list[WeakBullet] = []
    for bullet in bullets:
        issues: list[str] = []
        weak = weak_start(bullet)
        if weak:
            issues.append(f"Starts with a weak phrase ('{weak}'). Lead with an action verb.")
        elif not starts_with_action_verb(bullet):
            issues.append("Does not start with a recognised action verb.")
        if not has_measurable_impact(bullet):
            issues.append("No number, percentage or scale shown (only add real figures).")
        word_count = len(bullet.split())
        if word_count < 6:
            issues.append("Very short: say what you did and what came of it.")
        elif word_count > 35:
            issues.append("Very long: tighten it or split it in two.")
        if issues:
            found.append(WeakBullet(text=bullet[:300], issues=issues))
    found.sort(key=lambda w: -len(w.issues))
    return found[:10]


# ---------------- main entry point ----------------
def score_resume(resume: ParsedResume, jd: ParsedJD, use_semantic: bool = True) -> ATSReport:
    bullets = collect_bullets(resume)
    skills_c, missing_skills, missing_certs = score_skills(resume, jd)
    kw_c, missing_kw, matches, warnings = score_keywords(resume, jd, use_semantic)
    sections_c, missing_sections = score_sections(resume)
    components = [
        skills_c,
        kw_c,
        sections_c,
        score_formatting(resume),
        score_action_verbs(bullets),
        score_impact(bullets),
    ]

    applicable = [c for c in components if c.applicable]
    possible = sum(c.max_points for c in applicable)
    earned = sum(c.points for c in applicable)
    total = round(100 * earned / possible) if possible else 0
    if len(applicable) < len(components):
        warnings.append(
            "Some parts could not be calculated for this job description, so the remaining "
            "parts were rescaled to 100."
        )

    tips = [
        TIPS[c.key]
        for c in sorted(applicable, key=lambda c: c.points - c.max_points)
        if c.max_points - c.points >= 1.5
    ]
    return ATSReport(
        report_id=uuid.uuid4().hex,
        resume_id=resume.resume_id,
        jd_id=jd.jd_id,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        total_score=total,
        components=components,
        missing_skills=missing_skills,
        missing_keywords=missing_kw[:15],
        missing_sections=missing_sections,
        missing_certifications=missing_certs,
        weak_bullets=find_weak_bullets(bullets),
        semantic_matches=matches,
        semantic_used=bool(matches),
        improvement_tips=tips,
        warnings=warnings,
    )