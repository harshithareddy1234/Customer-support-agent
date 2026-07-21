from app.session import clear, get, get_or_create


def test_session_lifecycle():
    session_id = "test-session-lifecycle"
    clear(session_id)

    session = get_or_create(session_id)
    session["messages"].append({"role": "user", "content": "Hello"})

    assert get(session_id) is session
    assert get(session_id)["messages"][0]["content"] == "Hello"
    assert clear(session_id) is True
    assert get(session_id) is None
