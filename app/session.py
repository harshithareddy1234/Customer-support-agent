# app/session.py

from typing import Any


# Temporary in-memory storage
# Data disappears when the application restarts.
SESSIONS: dict[str, dict[str, Any]] = {}


def get_or_create(session_id: str) -> dict[str, Any]:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {
            "messages": [],
            "negative_sentiment_count": 0,
        }

    return SESSIONS[session_id]


def clear(session_id: str) -> bool:
    if session_id in SESSIONS:
        del SESSIONS[session_id]
        return True

    return False