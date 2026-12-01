import logging

from fastapi import APIRouter, HTTPException

from app.llm.gateway import LLMError, llm_available
from app.schemas.gap import RewriteRequest, RewriteResult
from app.services import storage
from app.services.bullet_rewriter import rewrite_bullet

router = APIRouter(tags=["rewrite"])
logger = logging.getLogger("jobready.rewrite")


@router.post("/rewrite", response_model=RewriteResult)
def rewrite(payload: RewriteRequest) -> RewriteResult:
    """Rephrase ONE bullet without adding facts. The bullet is sent to the LLM provider."""
    if not llm_available():
        raise HTTPException(status_code=503, detail="No LLM is configured. See .env.example.")

    keywords: list[str] = []
    if payload.jd_id:
        jd = storage.load_jd(payload.jd_id)
        if jd is None:
            raise HTTPException(status_code=404, detail="Job description not found.")
        keywords = [
            s.name for s in jd.skills
            if s.importance == "required" and s.category not in {"soft", "certification"}
        ][:12]

    try:
        result = rewrite_bullet(payload.bullet, keywords)
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    logger.info("Rewrite status=%s", result.status)  # never log the bullet text
    return result