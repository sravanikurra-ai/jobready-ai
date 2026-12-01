"""Score a real resume against a JD text file, with no server:

    python -m scripts.try_ats my_resume.pdf jd.txt
    python -m scripts.try_ats my_resume.pdf jd.txt --no-semantic

Nothing is saved to disk.
"""

import sys
from pathlib import Path

from app.config import get_settings
from app.core.file_validation import FileValidationError, validate_upload
from app.services.ats_scorer import score_resume
from app.services.jd_parser import parse_jd_text
from app.services.resume_parser import parse_resume_text
from app.services.text_extraction import ExtractionError, extract_text


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    use_semantic = "--no-semantic" not in sys.argv
    if len(args) != 2:
        print("Usage: python -m scripts.try_ats resume.pdf jd.txt [--no-semantic]")
        raise SystemExit(1)
    sys.stdout.reconfigure(encoding="utf-8")

    resume_path = Path(args[0])
    content = resume_path.read_bytes()
    settings = get_settings()
    try:
        ext = validate_upload(
            resume_path.name, content, settings.allowed_extension_set, settings.max_upload_bytes
        )
        doc = extract_text(content, ext)
    except (FileValidationError, ExtractionError) as exc:
        print(f"Could not read the resume: {exc}")
        raise SystemExit(1) from exc

    resume = parse_resume_text(doc.text, doc.links, "0" * 32, resume_path.name)
    jd = parse_jd_text(Path(args[1]).read_text(encoding="utf-8-sig"), "0" * 32)
    report = score_resume(resume, jd, use_semantic=use_semantic)

    print(f"\nATS ESTIMATE: {report.total_score}/100   (semantic used: {report.semantic_used})\n")
    for c in report.components:
        note = "" if c.applicable else "  (not scored)"
        print(f"{c.label:<22} {c.points:>5}/{c.max_points:<4}{note}")
        for line in c.details:
            print(f"      - {line}")
    print("\nMissing skills:", ", ".join(f"{m.name} ({m.importance})" for m in report.missing_skills))
    print("Missing sections:", ", ".join(report.missing_sections) or "none")
    print("Missing certifications:", ", ".join(report.missing_certifications) or "none")
    print("\nWeak bullets:")
    for w in report.weak_bullets[:5]:
        print(f"  * {w.text}")
        for issue in w.issues:
            print(f"      - {issue}")
    print("\nTips:")
    for tip in report.improvement_tips:
        print(f"  - {tip}")
    for warning in report.warnings:
        print(f"\nWARNING: {warning}")
    print(f"\n{report.disclaimer}")


if __name__ == "__main__":
    main()