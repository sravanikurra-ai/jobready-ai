"""Gap analysis (and optionally a roadmap) for a real resume + JD, no server:

    python -m scripts.try_gaps my_resume.pdf jd.txt
    python -m scripts.try_gaps my_resume.pdf jd.txt --roadmap --max 3
    python -m scripts.try_gaps my_resume.pdf jd.txt --roadmap --no-llm --no-verify
"""

import argparse
import sys

from app.llm.gateway import llm_available
from app.services.gap_analyzer import analyze_gaps
from app.services.roadmap_builder import build_roadmap
from scripts.common import load_resume_and_jd


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("resume")
    parser.add_argument("jd")
    parser.add_argument("--roadmap", action="store_true")
    parser.add_argument("--max", type=int, default=3)
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--no-verify", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    resume, jd = load_resume_and_jd(args.resume, args.jd)
    report = analyze_gaps(resume, jd)

    print(f"\nGAPS ({len(report.gaps)}), most important first:\n")
    for gap in report.gaps:
        print(f"{gap.priority:>2}. {gap.skill:<24} {gap.kind:<9} {gap.importance}")
    if report.ignored_soft_skills:
        print("\nSoft skills (not planned):", ", ".join(report.ignored_soft_skills))
    for note in report.notes:
        print(f"\nNote: {note}")

    if not args.roadmap:
        return
    roadmap = build_roadmap(
        resume,
        jd,
        report,
        max_items=args.max,
        only_skills=None,
        use_llm=not args.no_llm and llm_available(),
        verify_links=not args.no_verify,
    )
    for item in roadmap.items:
        print(f"\n=== {item.skill} [{item.kind}, {item.importance}] "
              f"~{item.estimated_hours}h (estimate, {item.generated_by}) ===")
        for i, step in enumerate(item.steps, start=1):
            print(f"  {i}. {step}")
        print(f"  Mini project: {item.mini_project.title}")
        print(f"      {item.mini_project.description}")
        for done in item.mini_project.done_when:
            print(f"      done when: {done}")
        for link in item.resources:
            flag = "OK " if link.status == "ok" else "?? "
            print(f"  {flag}[{link.kind}] {link.url}")
            if link.note:
                print(f"        note: {link.note}")
    for warning in roadmap.warnings:
        print(f"\nWARNING: {warning}")
    print(f"\n{roadmap.disclaimer}")


if __name__ == "__main__":
    main()