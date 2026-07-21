"""Small thread-safe in-memory session store.

This store is intentionally simple for learning. All sessions disappear when
FastAPI restarts. A production application would normally use Redis or a
persistent database instead.
"""

from __future__ import annotations

from threading import Lock
from typing import Any, TypedDict


class ChatMessage(TypedDict):
    role: str
    content: str


class SessionData(TypedDict):
    messages: list[ChatMessage]
    context: dict[str, Any]
    consecutive_negative_turns: int


_SESSIONS: dict[str, SessionData] = {}
_LOCK = Lock()


def get_or_create(session_id: str) -> SessionData:
    """Return an existing session or create an empty one."""

    with _LOCK:
        if session_id not in _SESSIONS:
            _SESSIONS[session_id] = {
                "messages": [],
                "context": {},
                "consecutive_negative_turns": 0,
            }
        return _SESSIONS[session_id]


def get(session_id: str) -> SessionData | None:
    """Return a session when it exists."""

    with _LOCK:
        return _SESSIONS.get(session_id)


def clear(session_id: str) -> bool:
    """Delete one session and report whether it existed."""

    with _LOCK:
        return _SESSIONS.pop(session_id, None) is not None
