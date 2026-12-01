import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.schemas.jd import JDRequest, ParsedJD
from app.services import storage
from app.services.jd_parser import parse_jd_text

router = APIRouter(prefix="/jds", tags=["job descriptions"])
logger = logging.getLogger("jobready.jds")

JdId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32-char id")]


@router.post("/parse", response_model=ParsedJD, status_code=201)
def parse_jd(payload: JDRequest) -> ParsedJD:
    """Paste a job description and get structured JSON back."""
    parsed = parse_jd_text(payload.text, storage.new_jd_id(), payload.title)
    storage.save_jd(parsed)
    logger.info(
        "Parsed JD id=%s chars=%d skills=%d warnings=%d",
        parsed.jd_id, len(parsed.raw_text), len(parsed.skills), len(parsed.warnings),
    )
    return parsed


@router.get("/{jd_id}", response_model=ParsedJD)
def read_jd(jd_id: JdId) -> ParsedJD:
    parsed = storage.load_jd(jd_id)
    if parsed is None:
        raise HTTPException(status_code=404, detail="Job description not found.")
    return parsed


@router.delete("/{jd_id}")
def remove_jd(jd_id: JdId) -> dict:
    if not storage.delete_jd(jd_id):
        raise HTTPException(status_code=404, detail="Job description not found.")
    logger.info("Deleted JD id=%s", jd_id)
    return {"deleted": True}