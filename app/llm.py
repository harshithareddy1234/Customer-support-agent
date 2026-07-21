"""DeepSeek client wrapper and all LLM-facing operations."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from openai import OpenAI

from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.database import get_database_schema_with_samples
from app.models import RouterDecision
from app.prompts import (
    QUESTION_REPHRASE_PROMPT,
    ROUTER_PROMPT,
    SQL_PROMPT,
    SUMMARISER_PROMPT,
)


@lru_cache(maxsize=1)
def get_client() -> OpenAI:
    """Create and cache the OpenAI-compatible DeepSeek client."""

    if not DEEPSEEK_API_KEY:
        raise RuntimeError(
            "DEEPSEEK_API_KEY is missing. Copy .env.example to .env and add the key."
        )
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)


def _message_content(response: Any) -> str:
    """Safely extract text from a chat-completion response."""

    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The language model returned an empty response.")
    return content.strip()


def resolve_question_with_memory(
    question: str,
    messages: list[dict[str, str]],
) -> str:
    """Turn a follow-up message into a standalone question."""

    if not messages:
        return question

    history_text = "\n".join(
        f'{message["role"]}: {message["content"]}' for message in messages[-6:]
    )
    prompt = QUESTION_REPHRASE_PROMPT.format(
        question=question,
        history_text=history_text,
    )
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "Rewrite follow-up questions only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    return _message_content(response)


def classify_question(question: str) -> RouterDecision:
    """Classify route, sentiment, and urgency with validated output."""

    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": ROUTER_PROMPT},
            {"role": "user", "content": question},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    try:
        return RouterDecision.model_validate_json(_message_content(response))
    except ValueError as error:
        raise RuntimeError("The router returned an invalid decision.") from error


def generate_sql_query(question: str) -> dict[str, Any]:
    """Ask the LLM for one parameterized, read-only SQLite query."""

    prompt = SQL_PROMPT.format(
        question=question,
        schema=get_database_schema_with_samples(sample_limit=2),
    )
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "Generate safe SQLite JSON only."},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    try:
        result = json.loads(_message_content(response))
    except json.JSONDecodeError as error:
        raise RuntimeError("The SQL generator returned invalid JSON.") from error

    if not isinstance(result, dict):
        raise RuntimeError("The SQL generator response must be a JSON object.")
    return result


def create_final_answer(
    question: str,
    route: str,
    vector_context: list[dict[str, str]],
    database_context: dict[str, Any],
) -> str:
    """Convert retrieved context into a customer-facing answer."""

    prompt = SUMMARISER_PROMPT.format(
        question=question,
        route=route,
        vector_context=json.dumps(vector_context, ensure_ascii=False),
        database_context=json.dumps(database_context, ensure_ascii=False, default=str),
    )
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are NovaAssist, a concise e-commerce support assistant.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return _message_content(response)
