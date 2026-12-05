import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.llm.gateway import llm_available
from app.schemas.interview import ID_PATTERN, QuestionRequest, QuestionSet
from app.services import storage
from app.services.question_generator import build_question_set

router = APIRouter(prefix="/interview", tags=["interview"])
logger = logging.getLogger("jobready.interview")

SetId = Annotated[str, Path(pattern=ID_PATTERN, description="32-char question set id")]


@router.post("/questions", response_model=QuestionSet, status_code=201)
def create_questions(payload: QuestionRequest) -> QuestionSet:
    """Practice questions for a job description (and your projects, if a resume is linked)."""
    jd = storage.load_jd(payload.jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Job description not found.")
    resume = None
    if payload.resume_id:
        resume = storage.load_parsed(payload.resume_id)
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")

    question_set = build_question_set(
        jd, resume, per_group=payload.per_group, use_llm=payload.use_llm and llm_available()
    )
    storage.save_questions(question_set)
    ai_count = sum(q.source == "ai" for q in question_set.questions)
    logger.info(
        "Question set id=%s questions=%d ai=%d",
        question_set.set_id, len(question_set.questions), ai_count,
    )
    return question_set


@router.get("/questions/{set_id}", response_model=QuestionSet)
def read_questions(set_id: SetId) -> QuestionSet:
    question_set = storage.load_questions(set_id)
    if question_set is None:
        raise HTTPException(status_code=404, detail="Question set not found.")
    return question_set


@router.delete("/questions/{set_id}")
def remove_questions(set_id: SetId) -> dict:
    if not storage.delete_questions(set_id):
        raise HTTPException(status_code=404, detail="Question set not found.")
    logger.info("Deleted question set id=%s", set_id)
    return {"deleted": True}