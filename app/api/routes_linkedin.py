import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.llm.gateway import llm_available
from app.schemas.linkedin import ID_PATTERN, LinkedInRequest, LinkedInReview
from app.services import storage
from app.services.linkedin_reviewer import review_profile

router = APIRouter(prefix="/linkedin", tags=["linkedin"])
logger = logging.getLogger("jobready.linkedin")

ReviewId = Annotated[str, Path(pattern=ID_PATTERN, description="32-char review id")]


@router.post("/review", response_model=LinkedInReview, status_code=201)
def create_review(payload: LinkedInRequest) -> LinkedInReview:
    """Review pasted LinkedIn sections. With AI drafts on, the pasted text is sent to the
    LLM provider. Link a resume_id to delete the review automatically with that resume."""
    jd = None
    if payload.jd_id:
        jd = storage.load_jd(payload.jd_id)
        if jd is None:
            raise HTTPException(status_code=404, detail="Job description not found.")
    resume = None
    if payload.resume_id:
        resume = storage.load_parsed(payload.resume_id)
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")

    review = review_profile(payload, jd, resume, use_llm=payload.use_llm and llm_available())
    storage.save_linkedin(review)
    # Privacy: ids and numbers only, never profile text
    logger.info(
        "LinkedIn review id=%s total=%d ai=%s",
        review.review_id, review.total_score, review.improved.generated_by,
    )
    return review


@router.get("/{review_id}", response_model=LinkedInReview)
def read_review(review_id: ReviewId) -> LinkedInReview:
    review = storage.load_linkedin(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found.")
    return review


@router.delete("/{review_id}")
def remove_review(review_id: ReviewId) -> dict:
    if not storage.delete_linkedin(review_id):
        raise HTTPException(status_code=404, detail="Review not found.")
    logger.info("Deleted LinkedIn review id=%s", review_id)
    return {"deleted": True}