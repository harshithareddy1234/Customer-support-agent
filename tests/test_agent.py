from unittest.mock import Mock

import pytest

from app import agent
from app.models import RouterDecision
from app.session import clear, get


def test_agent_returns_consistent_response(monkeypatch: pytest.MonkeyPatch):
    session_id = "agent-test-session"
    clear(session_id)
    log_spy = Mock()

    monkeypatch.setattr(agent.performance_logger, "info", log_spy)
    monkeypatch.setattr(agent, "resolve_question_with_memory", lambda q, _: q)
    monkeypatch.setattr(
        agent,
        "classify_question",
        lambda _: RouterDecision(route="vector", sentiment="neutral", urgency="low"),
    )
    monkeypatch.setattr(
        agent,
        "search_documents",
        lambda _: [{"text": "Refunds take 5 days.", "source": "refund_policy.pdf"}],
    )
    monkeypatch.setattr(agent, "create_final_answer", lambda **_: "Refunds take 5 days.")

    response = agent.answer_question("How long do refunds take?", session_id)
    response_data = response.model_dump()

    assert response.answer == "Refunds take 5 days."
    assert response.sources == ["refund_policy.pdf"]
    assert response.session_id == session_id
    assert "latency" not in response_data
    assert "generated_at_utc" not in response_data
    assert log_spy.call_count == 1
    assert "agent_request_completed" in log_spy.call_args.args[0]
    assert len(get(session_id)["messages"]) == 2


def test_high_urgency_is_saved_and_escalated(monkeypatch: pytest.MonkeyPatch):
    session_id = "agent-escalation-session"
    clear(session_id)
    log_spy = Mock()

    monkeypatch.setattr(agent.performance_logger, "info", log_spy)
    monkeypatch.setattr(agent, "resolve_question_with_memory", lambda q, _: q)
    monkeypatch.setattr(
        agent,
        "classify_question",
        lambda _: RouterDecision(route="database", sentiment="negative", urgency="high"),
    )

    response = agent.answer_question("This is urgent!", session_id)

    assert response.escalated is True
    assert "human support" in response.answer
    assert log_spy.call_count == 1
    assert log_spy.call_args.args[5] == "true"
    assert get(session_id)["messages"][-1]["role"] == "assistant"
