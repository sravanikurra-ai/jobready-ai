"""Shared helpers for scripts: load a resume file and a JD text file with no server."""

from pathlib import Path

from app.config import get_settings
from app.core.file_validation import FileValidationError, validate_upload
from app.services.jd_parser import parse_jd_text
from app.services.resume_parser import parse_resume_text
from app.services.text_extraction import ExtractionError, extract_text


def load_resume(resume_file: str):
    path = Path(resume_file)
    settings = get_settings()
    content = path.read_bytes()
    try:
        ext = validate_upload(
            path.name, content, settings.allowed_extension_set, settings.max_upload_bytes
        )
        doc = extract_text(content, ext)
    except (FileValidationError, ExtractionError) as exc:
        print(f"Could not read the resume: {exc}")
        raise SystemExit(1) from exc
    return parse_resume_text(doc.text, doc.links, "0" * 32, path.name)


def load_jd(jd_file: str):
    return parse_jd_text(Path(jd_file).read_text(encoding="utf-8-sig"), "0" * 32)


def load_resume_and_jd(resume_file: str, jd_file: str):
    return load_resume(resume_file), load_jd(jd_file)