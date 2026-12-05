import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.api.routes_ats import router as ats_router
from app.api.routes_gap import router as gap_router
from app.api.routes_health import router as health_router
from app.api.routes_interview import router as interview_router
from app.api.routes_jd import router as jd_router
from app.api.routes_mock import router as mock_router
from app.api.routes_resume import router as resume_router
from app.api.routes_rewrite import router as rewrite_router
from app.config import get_settings
from app.logging_config import setup_logging

logger = logging.getLogger("jobready")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info("Starting %s (env=%s)", settings.app_name, settings.environment)
    yield
    logger.info("Shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = uuid.uuid4().hex[:8]
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %s (%.1f ms) [req=%s]",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response

    app.include_router(health_router)
    app.include_router(resume_router)
    app.include_router(jd_router)
    app.include_router(ats_router)
    app.include_router(gap_router)
    app.include_router(rewrite_router)
    app.include_router(interview_router)
    app.include_router(mock_router)
    return app


app = create_app()