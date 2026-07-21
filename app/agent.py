"""Core orchestration for routing, retrieval, memory, and escalation."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from uuid import uuid4

from app.database import query_database
from app.llm import (
    classify_question,
    create_final_answer,
    generate_sql_query,
    resolve_question_with_memory,
)
from app.logging_config import get_file_logger
from app.models import ChatResponse, RouterDecision
from app.session import ChatMessage, get_or_create
from app.vector_db import search_documents

_NEGATIVE_TURN_LIMIT = 3
performance_logger = get_file_logger("novacart.performance")


@dataclass
class AgentTimings:
    """Internal timing measurements written to logs, never API responses."""

    memory_ms: float = 0.0
    routing_ms: float = 0.0
    vector_search_ms: float | None = None
    sql_generation_ms: float | None = None
    database_query_ms: float | None = None
    answer_generation_ms: float | None = None
    total_ms: float = 0.0


def _add_message(messages: list[ChatMessage], role: str, content: str) -> None:
    messages.append({"role": role, "content": content})


def _escalation_message() -> str:
    return (
        "I’m sorry this has not been resolved. "
        "I’m bringing in a human support agent to assist you."
    )


def _make_response(
    *,
    answer: str,
    session_id: str,
    decision: RouterDecision,
    sources: list[str] | None = None,
    escalated: bool = False,
) -> ChatResponse:
    return ChatResponse(
        answer=answer,
        sources=sources or [],
        session_id=session_id,
        route=decision.route,
        sentiment=decision.sentiment,
        urgency=decision.urgency,
        escalated=escalated,
    )


def _elapsed_ms(started_at: float) -> float:
    """Return elapsed monotonic time in milliseconds."""

    return round((perf_counter() - started_at) * 1_000, 2)


def _safe_log_value(value: str, maximum_length: int = 120) -> str:
    """Prevent user-controlled identifiers from creating forged log lines."""

    return value.replace("\n", "_").replace("\r", "_")[:maximum_length]


def _format_optional_timing(value: float | None) -> str:
    return "not_used" if value is None else f"{value:.2f}"


def _log_performance(
    *,
    session_id: str,
    decision: RouterDecision,
    escalated: bool,
    timings: AgentTimings,
) -> None:
    """Write one structured, human-readable performance line to the log."""

    performance_logger.info(
        "agent_request_completed "
        "session_id=%s route=%s sentiment=%s urgency=%s escalated=%s "
        "memory_ms=%.2f routing_ms=%.2f vector_search_ms=%s "
        "sql_generation_ms=%s database_query_ms=%s "
        "answer_generation_ms=%s total_ms=%.2f",
        _safe_log_value(session_id),
        decision.route,
        decision.sentiment,
        decision.urgency,
        str(escalated).lower(),
        timings.memory_ms,
        timings.routing_ms,
        _format_optional_timing(timings.vector_search_ms),
        _format_optional_timing(timings.sql_generation_ms),
        _format_optional_timing(timings.database_query_ms),
        _format_optional_timing(timings.answer_generation_ms),
        timings.total_ms,
    )


def answer_question(question: str, session_id: str | None = None) -> ChatResponse:
    """Answer one customer message and log stage-level server latency."""

    total_started_at = perf_counter()
    timings = AgentTimings()

    clean_question = question.strip()
    if not clean_question:
        raise ValueError("The message cannot be empty.")

    resolved_session_id = session_id or str(uuid4())
    session = get_or_create(resolved_session_id)
    messages = session["messages"]

    stage_started_at = perf_counter()
    resolved_question = resolve_question_with_memory(clean_question, messages)
    timings.memory_ms = _elapsed_ms(stage_started_at)
    _add_message(messages, "user", clean_question)

    stage_started_at = perf_counter()
    decision = classify_question(resolved_question)
    timings.routing_ms = _elapsed_ms(stage_started_at)

    if decision.sentiment == "negative":
        session["consecutive_negative_turns"] += 1
    else:
        session["consecutive_negative_turns"] = 0

    should_escalate = (
        decision.urgency == "high"
        or session["consecutive_negative_turns"] >= _NEGATIVE_TURN_LIMIT
    )
    if should_escalate:
        answer = _escalation_message()
        _add_message(messages, "assistant", answer)
        timings.total_ms = _elapsed_ms(total_started_at)
        _log_performance(
            session_id=resolved_session_id,
            decision=decision,
            escalated=True,
            timings=timings,
        )
        return _make_response(
            answer=answer,
            session_id=resolved_session_id,
            decision=decision,
            escalated=True,
        )

    vector_context: list[dict[str, str]] = []
    database_context: dict[str, object] = {"rows": [], "needs_clarification": ""}

    if decision.route in {"vector", "mixed"}:
        stage_started_at = perf_counter()
        vector_context = search_documents(resolved_question)
        timings.vector_search_ms = _elapsed_ms(stage_started_at)

    if decision.route in {"database", "mixed"}:
        stage_started_at = perf_counter()
        sql_response = generate_sql_query(resolved_question)
        timings.sql_generation_ms = _elapsed_ms(stage_started_at)

        stage_started_at = perf_counter()
        database_context = query_database(sql_response)
        timings.database_query_ms = _elapsed_ms(stage_started_at)

    stage_started_at = perf_counter()
    answer = create_final_answer(
        question=resolved_question,
        route=decision.route,
        vector_context=vector_context,
        database_context=database_context,
    )
    timings.answer_generation_ms = _elapsed_ms(stage_started_at)
    _add_message(messages, "assistant", answer)

    sources = sorted(
        {item["source"] for item in vector_context if item.get("source")}
    )
    timings.total_ms = _elapsed_ms(total_started_at)
    _log_performance(
        session_id=resolved_session_id,
        decision=decision,
        escalated=False,
        timings=timings,
    )
    return _make_response(
        answer=answer,
        session_id=resolved_session_id,
        decision=decision,
        sources=sources,
    )
