"""FastAPI entry point for the NovaCart support backend."""

from __future__ import annotations

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, status
from starlette.responses import Response

from app.agent import answer_question
from app.database import create_tables, seed_database
from app.logging_config import get_file_logger
from app.models import ChatRequest, ChatResponse, SessionResponse
from app.session import clear, get

application_logger = get_file_logger("novacart.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Prepare the local sample database when the API starts."""

    create_tables()
    seed_database()
    application_logger.info("application_started")
    yield
    application_logger.info("application_stopped")


app = FastAPI(
    title="NovaCart Support Agent",
    description="RAG + SQL customer-support API using DeepSeek.",
    version="2.2.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def log_http_request(request: Request, call_next) -> Response:
    """Record endpoint status and server processing time without exposing it."""

    started_at = perf_counter()
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = round((perf_counter() - started_at) * 1_000, 2)
        application_logger.info(
            "http_request_completed method=%s path=%s status_code=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            status_code,
            duration_ms,
        )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        return answer_question(request.message, request.session_id)
    except ValueError as error:
        application_logger.warning(
            "chat_request_rejected session_id=%s reason=%s",
            request.session_id or "new",
            str(error),
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        application_logger.exception(
            "chat_request_failed session_id=%s",
            request.session_id or "new",
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error


@app.get("/session/{session_id}", response_model=SessionResponse)
def read_session(session_id: str) -> SessionResponse:
    session = get(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )

    return SessionResponse(
        session_id=session_id,
        messages=session["messages"],
        context=session["context"],
    )


@app.delete("/session/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: str) -> None:
    if not clear(session_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )
