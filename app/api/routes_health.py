from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Used by you, by deployment platforms, and by monitors to check the app is alive.
    Never return secret values here, only whether they are configured."""
    s = get_settings()
    return {
        "status": "ok",
        "app": s.app_name,
        "environment": s.environment,
        "llm_provider": s.llm_provider,
        "llm_key_configured": bool(s.gemini_api_key or s.groq_api_key),
    }