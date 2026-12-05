import logging
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Path, UploadFile

from app.config import get_settings
from app.core.file_validation import FileValidationError, validate_upload
from app.schemas.resume import ParsedResume
from app.services import storage
from app.services.resume_parser import parse_resume_text
from app.services.text_extraction import ExtractionError, extract_text

router = APIRouter(prefix="/resumes", tags=["resumes"])
logger = logging.getLogger("jobready.resumes")

ResumeId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32-char resume id")]


@router.post("/parse", response_model=ParsedResume, status_code=201)
def parse_resume(
    file: Annotated[UploadFile, File(description="PDF or DOCX resume")],
) -> ParsedResume:
    """Upload a resume and get structured JSON back.
    (A plain `def` route runs in a thread pool, so slow parsing never blocks other requests.)"""
    settings = get_settings()
    content = file.file.read(settings.max_upload_bytes + 1)  # never read more than the limit

    try:
        ext = validate_upload(
            file.filename, content, settings.allowed_extension_set, settings.max_upload_bytes
        )
        doc = extract_text(content, ext)
    except FileValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    safe_name = PurePath((file.filename or "").replace("\\", "/")).name[:100]
    parsed = parse_resume_text(doc.text, doc.links, storage.new_resume_id(), safe_name)
    storage.save_parsed(parsed)

    # Privacy: log ids and counts only, never names, filenames or resume content
    logger.info(
        "Parsed resume id=%s type=%s chars=%d sections=%s warnings=%d",
        parsed.resume_id, ext, len(parsed.raw_text), parsed.sections_found, len(parsed.warnings),
    )
    return parsed


@router.get("/{resume_id}", response_model=ParsedResume)
def get_resume(resume_id: ResumeId) -> ParsedResume:
    parsed = storage.load_parsed(resume_id)
    if parsed is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return parsed


@router.delete("/{resume_id}")
def delete_resume(resume_id: ResumeId) -> dict:
    """Privacy endpoint: deletes the stored resume AND everything derived from it."""
    if not storage.delete_parsed(resume_id):
        raise HTTPException(status_code=404, detail="Resume not found.")
    reports = storage.delete_reports_for_resume(resume_id)
    roadmaps = storage.delete_roadmaps_for_resume(resume_id)
    questions = storage.delete_questions_for_resume(resume_id)
    mocks = storage.delete_mock_for_resume(resume_id)
    logger.info(
        "Deleted resume id=%s (and %d ATS reports, %d roadmaps, %d question sets, %d mock sessions)",
        resume_id, reports, roadmaps, questions, mocks,
    )
    return {"deleted": True}