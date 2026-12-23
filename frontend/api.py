import json
import os
from typing import Any, Callable, Optional

import requests

# Override with the OMNICOPY_API_URL env var (or API_URL in Streamlit secrets).
BASE_URL = (os.environ.get("OMNICOPY_API_URL") or "http://localhost:8000").rstrip("/")
TIMEOUT = 30


class APIError(Exception):
    """Readable error returned by the backend or network layer."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


def _error_detail(response: requests.Response) -> str:
    """Extract a readable message from an error response of any shape."""
    try:
        body = response.json()
    except ValueError:
        return response.text.strip()[:500] or f"Request failed ({response.status_code})."

    detail = body.get("detail", body) if isinstance(body, dict) else body
    if isinstance(detail, list):
        detail = "; ".join(
            str(item.get("msg", item)) if isinstance(item, dict) else str(item)
            for item in detail
        )
    return str(detail) or f"Request failed ({response.status_code})."


def _request(
    method: str,
    path: str,
    token: Optional[str] = None,
    **kwargs
) -> Any:
    headers = kwargs.pop("headers", {}) or {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method=method,
            url=f"{BASE_URL}{path}",
            headers=headers,
            timeout=kwargs.pop("timeout", TIMEOUT),
            **kwargs,
        )
    except requests.exceptions.ConnectionError:
        raise APIError(
            "Cannot connect to the backend. Make sure FastAPI is running at "
            f"{BASE_URL}."
        )
    except requests.exceptions.Timeout:
        raise APIError("The server took too long to respond. Please try again.")
    except requests.exceptions.RequestException as exc:
        raise APIError(f"Network error: {exc}")

    if response.status_code >= 400:
        raise APIError(_error_detail(response), response.status_code)

    if response.status_code == 204 or not response.content:
        return None

    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        return response.json()

    return response.text


def request(method: str, path: str, token: Optional[str] = None, **kwargs):
    """Public request helper used for the backend health check."""
    return _request(method, path, token, **kwargs)


# ---------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------

def register_user(name: str, email: str, password: str):
    return _request(
        "POST",
        "/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
        },
    )


def login_user(email: str, password: str):
    return _request(
        "POST",
        "/auth/login",
        data={
            "username": email,
            "password": password,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )


def get_current_user(token: str):
    return _request("GET", "/auth/me", token)


# ---------------------------------------------------------------------
# TICKETS
# ---------------------------------------------------------------------

def get_tickets(token: str):
    return _request("GET", "/tickets", token) or []


def get_ticket(token: str, ticket_id: int):
    return _request("GET", f"/tickets/{ticket_id}", token)


def create_ticket(token: str, title: str, description: str):
    return _request(
        "POST",
        "/tickets",
        token,
        json={
            "title": title,
            "description": description,
        },
    )


def update_ticket_status(token: str, ticket_id: int, status: str):
    return _request(
        "PATCH",
        f"/tickets/{ticket_id}/status",
        token,
        json={"status": status},
    )


def resolve_ticket(token: str, ticket_id: int, resolution: str):
    return _request(
        "POST",
        f"/tickets/{ticket_id}/resolve",
        token,
        json={"resolution": resolution},
    )


def delete_ticket(token: str, ticket_id: int):
    return _request("DELETE", f"/tickets/{ticket_id}", token)


def search_similar_tickets(token: str, query: str, limit: int = 3):
    return _request(
        "GET",
        "/tickets/search/similar",
        token,
        params={"query": query, "limit": limit},
    )


# ---------------------------------------------------------------------
# AI SUGGESTIONS AND CHAT STREAMING
# ---------------------------------------------------------------------


def _stream_post(
    path,
    token,
    payload=None,
    on_delta=None,
    on_snapshot=None,
):
    """
    Reads Server-Sent Events and returns the final event payload.

    Delta events are appended.
    Suggestion snapshots replace the displayed content.
    """

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "text/event-stream",
    }

    try:
        response = requests.post(
            f"{BASE_URL}{path}",
            headers=headers,
            json=payload,
            stream=True,
            timeout=(10, 600),
        )
    except requests.exceptions.RequestException as exc:
        raise APIError(f"Could not start the AI response: {exc}")

    if response.status_code >= 400:
        message = _error_detail(response)
        status_code = response.status_code
        response.close()
        raise APIError(message, status_code)

    response.encoding = "utf-8"

    final_result = None
    event_name = ""

    try:
        for raw_line in response.iter_lines(
            chunk_size=1,
            decode_unicode=True,
        ):
            if raw_line is None:
                continue

            line = raw_line.strip()

            if not line:
                event_name = ""
                continue

            if line.startswith("event:"):
                event_name = line[6:].strip().lower()
                continue

            if not line.startswith("data:"):
                continue

            raw_data = line[5:].strip()

            if raw_data == "[DONE]":
                break

            try:
                data = json.loads(raw_data)
            except ValueError:
                data = {"text": raw_data}

            if not isinstance(data, dict):
                data = {"text": str(data)}

            current_event = str(
                data.get("event") or data.get("type") or event_name
            ).lower()

            # Handle errors.
            if current_event in {"error", "failed"} or data.get("error"):
                error_value = data.get("error")
                message = data.get("message") or data.get("detail")

                if isinstance(error_value, dict):
                    message = (
                        message
                        or error_value.get("detail")
                        or error_value.get("message")
                        or error_value.get("error")
                    )
                elif error_value:
                    message = message or error_value

                if isinstance(message, dict):
                    message = (
                        message.get("detail")
                        or message.get("message")
                        or json.dumps(message)
                    )

                status_code = data.get("status_code") or data.get("status")

                try:
                    status_code = int(status_code) if status_code else None
                except (TypeError, ValueError):
                    status_code = None

                raise APIError(
                    str(message or "AI request failed."),
                    status_code,
                )

            # Handle progressive AI suggestion snapshots.
            if current_event == "suggestion_snapshot":
                snapshot = data.get("snapshot")

                if snapshot is not None and on_snapshot:
                    on_snapshot(str(snapshot))

                continue

            # Handle incremental chat text.
            delta = next(
                (
                    data[key]
                    for key in (
                        "delta",
                        "suggestion_delta",
                        "chat_delta",
                        "text_delta",
                        "content_delta",
                    )
                    if data.get(key) is not None
                ),
                None,
            )

            if delta is not None:
                if on_delta:
                    on_delta(str(delta))

                continue

            # Handle final response.
            if current_event in {
                "complete",
                "completed",
                "done",
                "final",
            }:
                final_result = (
                    data.get("result")
                    or data.get("data")
                    or data.get("response")
                    or data
                )
                continue

            # Handle final responses without an event name.
            if any(
                key in data
                for key in (
                    "suggestions",
                    "conversation_id",
                    "message",
                    "response",
                )
            ):
                final_result = data

    except requests.exceptions.Timeout:
        raise APIError(
            "AI generation timed out after 10 minutes. "
            "Check the backend logs before retrying."
        )

    except requests.exceptions.RequestException as exc:
        raise APIError(
            f"The AI response was interrupted: {exc}"
        )

    finally:
        response.close()

    return final_result or {}



def stream_ticket_suggestions(
    token,
    ticket_id,
    on_snapshot=None,
):
    return _stream_post(
        f"/tickets/{ticket_id}/suggestions",
        token,
        payload=None,
        on_snapshot=on_snapshot,
    )

def chat_with_ticket(
    token: str,
    ticket_id: int,
    message: str,
    conversation_id: Optional[int] = None,
    on_delta: Optional[Callable[[str], None]] = None,
):
    payload = {"message": message}

    if conversation_id is not None:
        payload["conversation_id"] = conversation_id

    return _stream_post(
        f"/tickets/{ticket_id}/chat",
        token,
        payload=payload,
        on_delta=on_delta,
    )


# ---------------------------------------------------------------------
# CONVERSATIONS
# ---------------------------------------------------------------------

def list_ticket_conversations(token: str, ticket_id: int):
    return _request(
        "GET",
        f"/tickets/{ticket_id}/conversations",
        token,
    ) or []


def get_conversation(token: str, conversation_id: int):
    return _request(
        "GET",
        f"/conversations/{conversation_id}",
        token,
    )


# ---------------------------------------------------------------------
# FEEDBACK
# ---------------------------------------------------------------------

def submit_feedback(
    token: str,
    ticket_id: int,
    selected_suggestion: str,
    worked: bool,
    comments: Optional[str] = None,
):
    return _request(
        "POST",
        f"/tickets/{ticket_id}/feedback",
        token,
        json={
            "selected_suggestion": selected_suggestion,
            "worked": worked,
            "comments": comments,
        },
    )


# ---------------------------------------------------------------------
# ANALYTICS
# ---------------------------------------------------------------------

def get_dashboard_analytics(token: str):
    return _request("GET", "/analytics/dashboard", token)


def get_feedback_analytics(token: str):
    return _request("GET", "/analytics/feedback", token)


def get_suggestion_performance(token: str):
    return _request("GET", "/analytics/suggestion-performance", token)
