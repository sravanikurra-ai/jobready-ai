"""Turn 'resume vs JD' into a prioritised list of gaps. Pure code: no LLM, no web."""

from app.schemas.gap import Gap, GapReport
from app.schemas.jd import ParsedJD
from app.schemas.resume import ParsedResume
from app.services.ats_scorer import SKILL_WEIGHT
from app.services.skill_taxonomy import find_skills

KIND_FACTOR = {"missing": 1.0, "unproven": 0.5}  # unproven = quicker to fix
CERT_FACTOR = 0.5  # certificates matter less than demonstrated skills


def _shown_skills(resume: ParsedResume) -> set[str]:
    text = "\n".join(
        " ".join([e.header, *e.details]) for e in [*resume.experience, *resume.projects]
    )
    return {name for name, _ in find_skills(text)}


def analyze_gaps(resume: ParsedResume, jd: ParsedJD) -> GapReport:
    listed = {name for name, _ in find_skills(resume.raw_text)}
    shown = _shown_skills(resume)
    scored: list[tuple[float, Gap]] = []
    soft: list[str] = []

    for skill in jd.skills:
        if skill.category == "soft":
            soft.append(skill.name)
            continue
        if skill.category == "certification":
            if skill.name in listed:
                continue
            kind, factor = "missing", CERT_FACTOR
            reason = (
                f"The JD mentions the {skill.name} certification ({skill.importance}) and it "
                "is not on your resume."
            )
        elif skill.name in shown:
            continue
        elif skill.name in listed:
            kind, factor = "unproven", KIND_FACTOR["unproven"]
            reason = (
                f"{skill.name} is listed on your resume but no project or job shows it. "
                "Prove it with a small project."
            )
        else:
            kind, factor = "missing", KIND_FACTOR["missing"]
            reason = (
                f"The JD asks for {skill.name} ({skill.importance}) and it is not on your "
                "resume. Learn it first, and add it only once you have really used it."
            )
        score = SKILL_WEIGHT[skill.importance] * factor + min(skill.mentions, 5) * 0.05
        gap = Gap(
            skill=skill.name,
            category=skill.category,
            importance=skill.importance,
            kind=kind,
            priority=0,
            reason=reason,
        )
        scored.append((score, gap))

    scored.sort(key=lambda pair: -pair[0])  # stable: ties keep the JD's order
    gaps = [gap.model_copy(update={"priority": i}) for i, (_, gap) in enumerate(scored, start=1)]

    notes = [
        (
            "Importance labels come from the JD's headings and wording and can be wrong. "
            "Read each skill's evidence in the JD before you decide what to learn."
        )
    ]
    if not gaps:
        notes.append("No gaps found against this job description.")
    return GapReport(
        resume_id=resume.resume_id,
        jd_id=jd.jd_id,
        gaps=gaps,
        ignored_soft_skills=soft,
        notes=notes,
    )