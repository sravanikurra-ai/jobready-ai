import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.config import get_settings
from app.schemas.ats import ATSReport, ATSRequest
from app.services import storage
from app.services.ats_scorer import score_resume

router = APIRouter(prefix="/ats", tags=["ats"])
logger = logging.getLogger("jobready.ats")

ReportId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32-char report id")]


@router.post("/score", response_model=ATSReport, status_code=201)
def score(payload: ATSRequest) -> ATSReport:
    """Score a parsed resume against a parsed job description (an estimate)."""
    resume = storage.load_parsed(payload.resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    jd = storage.load_jd(payload.jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Job description not found.")

    use_semantic = payload.use_semantic and get_settings().semantic_enabled
    report = score_resume(resume, jd, use_semantic=use_semantic)
    storage.save_report(report)
    # Privacy: ids and numbers only, never resume text
    logger.info(
        "Scored resume=%s jd=%s total=%d semantic=%s",
        resume.resume_id, jd.jd_id, report.total_score, report.semantic_used,
    )
    return report


@router.get("/{report_id}", response_model=ATSReport)
def read_report(report_id: ReportId) -> ATSReport:
    report = storage.load_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    return report


@router.delete("/{report_id}")
def remove_report(report_id: ReportId) -> dict:
    if not storage.delete_report(report_id):
        raise HTTPException(status_code=404, detail="Report not found.")
    logger.info("Deleted ATS report id=%s", report_id)
    return {"deleted": True}