"""Generate practice interview questions with no server (nothing is saved):

    python -m scripts.try_questions jd.txt --resume my_resume.pdf
    python -m scripts.try_questions jd.txt --resume my_resume.pdf --per 4
    python -m scripts.try_questions jd.txt --no-llm
"""

import argparse
import sys

from app.llm.gateway import llm_available
from app.services.question_generator import CATEGORIES, build_question_set
from scripts.common import load_jd, load_resume


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("jd")
    parser.add_argument("--resume")
    parser.add_argument("--per", type=int, default=3)
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    jd = load_jd(args.jd)
    resume = load_resume(args.resume) if args.resume else None
    result = build_question_set(
        jd, resume, per_group=args.per, use_llm=not args.no_llm and llm_available()
    )

    print(f"\nPRACTICE QUESTIONS for: {result.role or 'the pasted job description'}")
    for category in CATEGORIES:
        group = [q for q in result.questions if q.category == category]
        if not group:
            continue
        print(f"\n=== {category.upper()} ===")
        for q in group:
            print(f"\n[{q.difficulty:<6}] ({q.source}) {q.question}")
            if q.why_asked:
                print(f"    why asked: {q.why_asked}")
            for tip in q.answer_tips:
                print(f"    tip: {tip}")
            for step in q.star_guidance:
                print(f"    STAR: {step}")
    for warning in result.warnings:
        print(f"\nWARNING: {warning}")
    print(f"\n{result.disclaimer}")


if __name__ == "__main__":
    main()