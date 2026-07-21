"""Streamlit chat interface for the NovaCart FastAPI backend."""

from __future__ import annotations

import hmac
import os
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

DEFAULT_API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
DEMO_USERNAME = os.getenv("STREAMLIT_USERNAME", "admin")
DEMO_PASSWORD = os.getenv("STREAMLIT_PASSWORD", "change-me")
REQUEST_TIMEOUT_SECONDS = 60

st.set_page_config(
    page_title="NovaCart Support",
    page_icon="🛍️",
    layout="centered",
)


def _is_valid_login(username: str, password: str) -> bool:
    """Compare demo credentials without exposing simple timing differences."""

    return hmac.compare_digest(username, DEMO_USERNAME) and hmac.compare_digest(
        password, DEMO_PASSWORD
    )


def _show_login() -> None:
    """Render a small environment-configured demo login form."""

    st.title("🛍️ NovaCart Support")
    st.caption("Sign in to open the customer-support demo.")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", use_container_width=True)

    if submitted:
        if _is_valid_login(username, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect username or password.")


def _api_request(
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
) -> requests.Response:
    api_url = st.session_state.api_url.rstrip("/")
    return requests.request(
        method,
        f"{api_url}{path}",
        json=json,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )



def _reset_chat() -> None:
    """Clear the backend session when possible, then reset local UI state."""

    backend_session_id = st.session_state.get("backend_session_id")
    if backend_session_id:
        try:
            _api_request("DELETE", f"/session/{backend_session_id}")
        except requests.RequestException:
            pass

    st.session_state.messages = []
    st.session_state.backend_session_id = None


def _render_message(message: dict[str, Any]) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            st.caption("Sources: " + ", ".join(message["sources"]))
        metadata = message.get("metadata")
        if metadata:
            routing_metadata = {
                key: metadata.get(key)
                for key in ("route", "sentiment", "urgency", "escalated")
            }
            with st.expander("Routing details"):
                st.json(routing_metadata)


def _initialise_state() -> None:
    st.session_state.setdefault("authenticated", False)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("backend_session_id", None)
    st.session_state.setdefault("api_url", DEFAULT_API_URL)


_initialise_state()

if not st.session_state.authenticated:
    _show_login()
    st.stop()

with st.sidebar:
    st.header("Settings")
    st.text_input("FastAPI URL", key="api_url")

    if st.button("Check API", use_container_width=True):
        try:
            response = _api_request("GET", "/health")
            response.raise_for_status()
            st.success("FastAPI is available.")
        except requests.RequestException as error:
            st.error(f"FastAPI is unavailable: {error}")

    if st.button("New conversation", use_container_width=True):
        _reset_chat()
        st.rerun()

    if st.button("Sign out", use_container_width=True):
        _reset_chat()
        st.session_state.authenticated = False
        st.rerun()

    st.divider()
    st.caption(
        "Demo login only. Use a real identity provider or backend-issued tokens "
        "before deploying publicly."
    )

st.title("🛍️ NovaCart Support")
st.caption("Ask about company policies, orders, shipments, products, or refunds.")

if not st.session_state.messages:
    st.info("Try: “Where is order ORD-1002?” or “How long do refunds take?”")

for stored_message in st.session_state.messages:
    _render_message(stored_message)

if prompt := st.chat_input("How can NovaCart help you?"):
    user_message = {"role": "user", "content": prompt}
    st.session_state.messages.append(user_message)
    _render_message(user_message)

    payload = {
        "message": prompt,
        "session_id": st.session_state.backend_session_id,
    }

    with st.chat_message("assistant"):
        with st.spinner("Checking the relevant information..."):
            try:
                response = _api_request("POST", "/chat", json=payload)
                response.raise_for_status()
                result = response.json()

                assistant_message = {
                    "role": "assistant",
                    "content": result["answer"],
                    "sources": result.get("sources", []),
                    "metadata": {
                        "route": result.get("route"),
                        "sentiment": result.get("sentiment"),
                        "urgency": result.get("urgency"),
                        "escalated": result.get("escalated", False),
                    },
                }
                st.session_state.backend_session_id = result["session_id"]
                st.session_state.messages.append(assistant_message)
                st.markdown(assistant_message["content"])
                if assistant_message["sources"]:
                    st.caption("Sources: " + ", ".join(assistant_message["sources"]))
                routing_metadata = {
                    key: assistant_message["metadata"].get(key)
                    for key in ("route", "sentiment", "urgency", "escalated")
                }
                with st.expander("Routing details"):
                    st.json(routing_metadata)
            except requests.RequestException as error:
                error_message = (
                    "I could not reach the support API. Start FastAPI and verify the "
                    f"URL in the sidebar. Details: {error}"
                )
                st.error(error_message)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error_message}
                )
            except (KeyError, ValueError) as error:
                error_message = f"The API returned an unexpected response: {error}"
                st.error(error_message)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error_message}
                )
