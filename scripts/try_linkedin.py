"""Review a pasted LinkedIn profile with no server (nothing is saved):

    python -m scripts.try_linkedin profile.txt --jd jd.txt --resume my_resume.pdf
    python -m scripts.try_linkedin profile.txt --no-llm
    python -m scripts.try_linkedin profile.txt --jd jd.txt --role "Junior AI Engineer"

profile.txt uses these headings on their own lines:
HEADLINE, ABOUT, EXPERIENCE, SKILLS, PROJECTS
"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from app.llm.gateway import llm_available
from app.schemas.linkedin import LinkedInRequest
from app.services.linkedin_reviewer import review_profile, split_profile_sections
from scripts.common import load_jd, load_resume


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("profile")
    parser.add_argument("--jd")
    parser.add_argument("--resume")
    parser.add_argument("--role")
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    sections = split_profile_sections(Path(args.profile).read_text(encoding="utf-8-sig"))
    try:
        payload = LinkedInRequest(**sections, target_role=args.role)
    except ValidationError:
        print("No sections found. Put HEADLINE, ABOUT, EXPERIENCE, SKILLS or PROJECTS on their "
              "own lines, with your text below each.")
        raise SystemExit(1) from None

    jd = load_jd(args.jd) if args.jd else None
    resume = load_resume(args.resume) if args.resume else None
    review = review_profile(payload, jd, resume, use_llm=not args.no_llm and llm_available())

    print(f"\nLINKEDIN REVIEW ESTIMATE: {review.total_score}/100   (target role: {review.target_role})\n")
    for section in review.sections:
        if not section.provided:
            print(f"{section.label:<12} not pasted (not scored)")
            continue
        print(f"{section.label:<12} {section.points:>5}/{section.max_points}")
        for c in section.checks:
            print(f"      [{c.status:<7}] {c.label}: {c.points}/{c.max_points} - {c.note}")

    if review.keywords:
        k = review.keywords
        print("\nKEYWORDS FOR THIS JOB")
        print("  Already in your profile:       ", ", ".join(k.in_profile) or "none")
        print("  On your resume, not in profile:", ", ".join(k.on_resume_not_in_profile) or "none")
        print("  Not shown anywhere (learn first):", ", ".join(k.not_yet_shown) or "none")
        print(f"  {k.note}")

    if review.weak_lines:
        print("\nWEAK EXPERIENCE LINES")
        for w in review.weak_lines[:5]:
            print(f"  * {w.text}")
            for issue in w.issues:
                print(f"      - {issue}")

    imp = review.improved
    print(f"\nAI DRAFTS ({imp.generated_by})")
    for i, option in enumerate(imp.headline_options, start=1):
        print(f"  Headline option {i}: {option}")
    if imp.about:
        print(f"\n  About draft:\n  {imp.about}")
    for q in imp.questions:
        print(f"  Question for you: {q}")
    for p in imp.problems:
        print(f"  Rejected: {p}")
    print(f"  {imp.note}")

    print("\nTIPS")
    for tip in review.tips:
        print(f"  - {tip}")
    for warning in review.warnings:
        print(f"\nWARNING: {warning}")
    print(f"\n{review.disclaimer}")


if __name__ == "__main__":
    main()