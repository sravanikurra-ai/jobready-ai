import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.llm.gateway import llm_available
from app.schemas.interview import ID_PATTERN
from app.schemas.mock import (
    AnswerRequest,
    AnswerResult,
    MockSession,
    MockStartRequest,
    Report,
    SessionView,
)
from app.services import storage
from app.services.mock_interview import (
    answer_turn,
    finish_session,
    start_session,
    to_view,
)
from app.services.question_generator import build_question_set

router = APIRouter(prefix="/mock", tags=["mock interview"])
logger = logging.getLogger("jobready.mock")

SessionId = Annotated[str, Path(pattern=ID_PATTERN, description="32-char session id")]


def _load(session_id: str) -> MockSession:
    session = storage.load_mock(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


@router.post("/sessions", response_model=SessionView, status_code=201)
def start(payload: MockStartRequest) -> SessionView:
    """Start a mock interview. The first question is in `current`."""
    jd = storage.load_jd(payload.jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Job description not found.")
    resume = None
    if payload.resume_id:
        resume = storage.load_parsed(payload.resume_id)
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")

    use_llm = payload.use_llm and llm_available()
    if payload.question_set_id:
        question_set = storage.load_questions(payload.question_set_id)
        if question_set is None:
            raise HTTPException(status_code=404, detail="Question set not found.")
        if question_set.jd_id != payload.jd_id:
            raise HTTPException(
                status_code=400, detail="That question set belongs to a different job description."
            )
    else:
        per_group = min(5, -(-payload.num_questions // 5) + 1)
        question_set = build_question_set(jd, resume, per_group=per_group, use_llm=use_llm)

    try:
        session = start_session(
            jd, resume, question_set, payload.num_questions, payload.follow_ups, use_llm
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    storage.save_mock(session)
    logger.info("Mock session id=%s ai=%s", session.session_id, use_llm)
    return to_view(session)


@router.get("/sessions/{session_id}", response_model=SessionView)
def read(session_id: SessionId) -> SessionView:
    return to_view(_load(session_id))


@router.post("/sessions/{session_id}/answer", response_model=AnswerResult)
def answer(session_id: SessionId, payload: AnswerRequest) -> AnswerResult:
    """Answer the current question and get feedback plus the next question."""
    session = _load(session_id)
    if session.status != "in_progress" or session.current is None:
        raise HTTPException(status_code=409, detail="This session is already finished.")
    resume = storage.load_parsed(session.resume_id) if session.resume_id else None

    answer_turn(session, payload.answer, payload.skip, resume)
    storage.save_mock(session)
    turn = session.turns[-1]
    # Privacy: ids and numbers only, never the answer text
    logger.info(
        "Mock answer session=%s turn=%d score=%.1f by=%s",
        session.session_id, len(session.turns), turn.feedback.score, turn.feedback.scored_by,
    )
    return AnswerResult(
        feedback=turn.feedback,
        next_question=session.current,
        status=session.status,
        report=session.report,
    )


@router.post("/sessions/{session_id}/finish", response_model=Report)
def finish(session_id: SessionId) -> Report:
    """End the interview early and get the report for what was answered."""
    session = _load(session_id)
    if session.status == "in_progress":
        finish_session(session)
        storage.save_mock(session)
    return session.report  # type: ignore[return-value]


@router.delete("/sessions/{session_id}")
def remove(session_id: SessionId) -> dict:
    if not storage.delete_mock(session_id):
        raise HTTPException(status_code=404, detail="Session not found.")
    logger.info("Deleted mock session id=%s", session_id)
    return {"deleted": True}