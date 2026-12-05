"""Practise a mock interview in the terminal (nothing is saved):

    python -m scripts.try_mock jd.txt --resume my_resume.pdf
    python -m scripts.try_mock jd.txt --resume my_resume.pdf --num 5 --no-followups
    python -m scripts.try_mock jd.txt --no-llm

Type your answer on ONE line and press Enter. Type 'skip' to skip, 'quit' to finish early.
"""

import argparse
import sys

from app.llm.gateway import llm_available
from app.schemas.mock import Feedback
from app.services.mock_interview import answer_turn, finish_session, start_session
from app.services.question_generator import build_question_set
from scripts.common import load_jd, load_resume


def show_feedback(fb: Feedback) -> None:
    print(f"\n  SCORE: {fb.score}/10  (by {fb.scored_by}; rules said {fb.rule_score})")
    if fb.cap_note:
        print(f"  {fb.cap_note}")
    for label, items in (("Good", fb.strengths), ("Improve", fb.improvements),
                         ("Technical (AI opinion, verify)", fb.technical_notes)):
        for item in items:
            print(f"  {label}: {item}")
    for fix in fb.language_fixes:
        print(f'  English: "{fix.original}" -> "{fix.corrected}" ({fix.reason})')
    if fb.better_answer:
        print(f"\n  BETTER ANSWER (from your facts only):\n  {fb.better_answer}")
        print(f"  {fb.better_answer_note}")
    elif fb.better_answer_problems:
        print(f"  {fb.better_answer_note}")
    for q in fb.questions_for_you:
        print(f"  Question for you: {q}")
    for note in fb.notes:
        print(f"  Note: {note}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("jd")
    parser.add_argument("--resume")
    parser.add_argument("--num", type=int, default=5)
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--no-followups", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    jd = load_jd(args.jd)
    resume = load_resume(args.resume) if args.resume else None
    use_llm = not args.no_llm and llm_available()
    pool = build_question_set(jd, resume, per_group=min(5, -(-args.num // 5) + 1), use_llm=use_llm)
    session = start_session(jd, resume, pool, args.num, not args.no_followups, use_llm)
    for warning in session.warnings:
        print(f"WARNING: {warning}")

    while session.current is not None:
        q = session.current
        label = "FOLLOW-UP" if q.kind == "follow_up" else q.category.upper()
        print(f"\n--- Question {q.number} [{label}, {q.difficulty}] ---\n{q.question}")
        for step in q.star_guidance:
            print(f"   STAR: {step}")
        text = input("\nYour answer (or 'skip' / 'quit'): ").strip()
        if not text:
            print("Type an answer, 'skip' or 'quit'.")
            continue
        if text.lower() == "quit":
            finish_session(session)
            break
        skip = text.lower() == "skip"
        answer_turn(session, "" if skip else text, skip, resume)
        show_feedback(session.turns[-1].feedback)

    report = session.report
    if report is None:
        return
    print(f"\n==== REPORT ====\nReadiness (estimate): {report.readiness_score}/100 "
          f"- {report.readiness_label}  (average {report.average_score}/10)")
    for r in report.category_results:
        print(f"  {r.category:<11} {r.average}/10 over {r.count} answer(s)")
    for title, items in (("Strengths", report.strengths), ("Weak areas", report.weak_areas),
                         ("Focus skills", report.focus_skills)):
        if items:
            print(f"\n{title}:")
            for item in items:
                print(f"  - {item}")
    print("\n7-DAY PLAN")
    for day in report.plan:
        print(f"  Day {day.day}: {day.focus}")
        for task in day.tasks:
            print(f"      - {task}")
    for warning in report.warnings:
        print(f"\nWARNING: {warning}")
    print(f"\n{report.disclaimer}")


if __name__ == "__main__":
    main()