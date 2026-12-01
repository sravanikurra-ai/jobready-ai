import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.config import get_settings
from app.llm.gateway import llm_available
from app.schemas.gap import GapReport, GapRequest, Roadmap, RoadmapRequest
from app.services import storage
from app.services.gap_analyzer import analyze_gaps
from app.services.roadmap_builder import build_roadmap

router = APIRouter(tags=["gaps and roadmaps"])
logger = logging.getLogger("jobready.gaps")

RoadmapId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32-char roadmap id")]


def _load_pair(resume_id: str, jd_id: str):
    resume = storage.load_parsed(resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    jd = storage.load_jd(jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Job description not found.")
    return resume, jd


@router.post("/gaps/analyze", response_model=GapReport)
def analyze(payload: GapRequest) -> GapReport:
    """Fast and free: no LLM, no web. Lists what is missing or unproven."""
    resume, jd = _load_pair(payload.resume_id, payload.jd_id)
    return analyze_gaps(resume, jd)


@router.post("/roadmaps", response_model=Roadmap, status_code=201)
def create_roadmap(payload: RoadmapRequest) -> Roadmap:
    """Slower: searches the web, checks links and (optionally) asks the LLM for plans."""
    resume, jd = _load_pair(payload.resume_id, payload.jd_id)
    report = analyze_gaps(resume, jd)
    settings = get_settings()
    roadmap = build_roadmap(
        resume,
        jd,
        report,
        max_items=payload.max_items,
        only_skills=[s[:60] for s in payload.only_skills] if payload.only_skills else None,
        use_llm=payload.use_llm and llm_available(),
        verify_links=payload.verify_links and settings.verify_links,
    )
    storage.save_roadmap(roadmap)
    logger.info(
        "Roadmap id=%s items=%d warnings=%d",
        roadmap.roadmap_id, len(roadmap.items), len(roadmap.warnings),
    )
    return roadmap


@router.get("/roadmaps/{roadmap_id}", response_model=Roadmap)
def read_roadmap(roadmap_id: RoadmapId) -> Roadmap:
    roadmap = storage.load_roadmap(roadmap_id)
    if roadmap is None:
        raise HTTPException(status_code=404, detail="Roadmap not found.")
    return roadmap


@router.delete("/roadmaps/{roadmap_id}")
def remove_roadmap(roadmap_id: RoadmapId) -> dict:
    if not storage.delete_roadmap(roadmap_id):
        raise HTTPException(status_code=404, detail="Roadmap not found.")
    logger.info("Deleted roadmap id=%s", roadmap_id)
    return {"deleted": True}