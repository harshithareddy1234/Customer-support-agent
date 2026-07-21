"""Shared data models used by the API and agent layers."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Route = Literal["vector", "database", "mixed"]
Sentiment = Literal["positive", "neutral", "negative"]
Urgency = Literal["low", "medium", "high"]


class RouterDecision(BaseModel):
    """Structured output expected from the routing LLM call."""

    route: Route
    sentiment: Sentiment
    urgency: Urgency


class ChatRequest(BaseModel):
    """Payload accepted by the POST /chat endpoint."""

    message: str = Field(min_length=1, max_length=4_000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    """Stable response returned by the support agent.

    Performance measurements are intentionally excluded from this public
    response and are written to the server log instead.
    """

    answer: str
    sources: list[str] = Field(default_factory=list)
    session_id: str
    route: Route
    sentiment: Sentiment
    urgency: Urgency
    escalated: bool = False


class SessionResponse(BaseModel):
    """Debug view of an in-memory conversation session."""

    session_id: str
    messages: list[dict[str, str]]
    context: dict[str, object]
