"""
API client for the Enterprise Incident Management System.
All communication with the FastAPI backend goes through this module.
No other Streamlit file should make direct HTTP requests.
"""

import os
import logging
from typing import Any, Optional

import requests

logger = logging.getLogger(__name__)

BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 10  # seconds


def _request(
    method: str,
    endpoint: str,
    *,
    params: Optional[dict] = None,
    payload: Optional[dict] = None,
    expected_statuses: tuple[int, ...] = (200,),
) -> tuple[bool, Any]:
    """
    Execute an HTTP request against the FastAPI backend.
    Returns (success: bool, data: dict | list | str).
    """
    try:
        resp = requests.request(
            method=method,
            url=f"{BASE_URL}{endpoint}",
            params=params,
            json=payload,
            timeout=TIMEOUT,
        )
        if resp.status_code in expected_statuses:
            if resp.status_code == 204 or not resp.content:
                return True, "Deleted successfully."
            return True, resp.json()
        return False, _extract_error(resp)
    except requests.exceptions.ConnectionError:
        return (
            False,
            f"Unable to connect to the backend. Please make sure the FastAPI server is running on {BASE_URL}.",
        )
    except requests.exceptions.Timeout:
        return False, "The request timed out. The backend may be overloaded."
    except Exception as exc:
        logger.error("Unexpected error in %s %s: %s", method, endpoint, exc)
        return False, f"An unexpected error occurred: {exc}"


def _get(endpoint: str, params: Optional[dict] = None) -> tuple[bool, Any]:
    """Make a GET request."""
    return _request("GET", endpoint, params=params, expected_statuses=(200,))


def _post(endpoint: str, payload: Optional[dict] = None) -> tuple[bool, Any]:
    """Make a POST request."""
    return _request("POST", endpoint, payload=payload or {}, expected_statuses=(200, 201))


def _put(endpoint: str, payload: dict) -> tuple[bool, Any]:
    """Make a PUT request."""
    return _request("PUT", endpoint, payload=payload, expected_statuses=(200,))


def _delete(endpoint: str) -> tuple[bool, str]:
    """Make a DELETE request."""
    return _request("DELETE", endpoint, expected_statuses=(204,))


def _extract_error(resp: requests.Response) -> str:
    """Extract a human-readable error message from an API response."""
    try:
        body = resp.json()
        if isinstance(body, dict):
            detail = body.get("detail", "")
            if isinstance(detail, list):
                # Pydantic validation error format
                messages = [f"{e.get('loc', [''][-1])}: {e.get('msg', '')}" for e in detail]
                return " | ".join(messages)
            return str(detail)
        return str(body)
    except Exception:
        return f"HTTP {resp.status_code}: {resp.text[:200]}"


# ─── Dashboard ───────────────────────────────────────────────────────────────────

def get_dashboard() -> tuple[bool, Any]:
    """Retrieve aggregated dashboard statistics."""
    return _get("/api/dashboard")


# ─── Incidents ───────────────────────────────────────────────────────────────────

def get_incidents(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
) -> tuple[bool, Any]:
    """Retrieve a filtered list of incidents."""
    params = {}
    if status:
        params["status"] = status
    if priority:
        params["priority"] = priority
    if category:
        params["category"] = category
    if search:
        params["search"] = search
    return _get("/api/incidents", params=params)


def get_incident(incident_id: int) -> tuple[bool, Any]:
    """Retrieve a single incident by ID."""
    return _get(f"/api/incidents/{incident_id}")


def create_incident(
    title: str,
    description: str,
    priority: str,
    category: str,
    reported_by: str,
) -> tuple[bool, Any]:
    """Create a new incident."""
    return _post("/api/incidents", {
        "title": title,
        "description": description,
        "priority": priority,
        "category": category,
        "reported_by": reported_by,
    })


def update_incident(incident_id: int, fields: dict) -> tuple[bool, Any]:
    """Partially update an incident's fields."""
    return _put(f"/api/incidents/{incident_id}", fields)


def delete_incident(incident_id: int) -> tuple[bool, str]:
    """Delete an incident by ID."""
    return _delete(f"/api/incidents/{incident_id}")


def assign_incident(incident_id: int, engineer_id: int) -> tuple[bool, Any]:
    """Assign an incident to an engineer."""
    return _post(f"/api/incidents/{incident_id}/assign", {"engineer_id": engineer_id})


def change_status(incident_id: int, new_status: str) -> tuple[bool, Any]:
    """Change the status of an incident."""
    return _post(f"/api/incidents/{incident_id}/status", {"new_status": new_status})


def add_comment(incident_id: int, engineer_id: int, comment: str) -> tuple[bool, Any]:
    """Add a comment to an incident."""
    return _post(f"/api/incidents/{incident_id}/comments", {
        "engineer_id": engineer_id,
        "comment": comment,
    })


def get_comments(incident_id: int) -> tuple[bool, Any]:
    """Retrieve all comments for an incident."""
    return _get(f"/api/incidents/{incident_id}/comments")


def resolve_incident(incident_id: int) -> tuple[bool, Any]:
    """Resolve an incident."""
    return _post(f"/api/incidents/{incident_id}/resolve")


def get_sla_breached() -> tuple[bool, Any]:
    """Retrieve all SLA-breached incidents."""
    return _get("/api/incidents/sla-breached")


# ─── Engineers ───────────────────────────────────────────────────────────────────

def get_engineers() -> tuple[bool, Any]:
    """Retrieve all engineers."""
    return _get("/api/engineers")


def get_engineer(engineer_id: int) -> tuple[bool, Any]:
    """Retrieve a single engineer by ID."""
    return _get(f"/api/engineers/{engineer_id}")


def create_engineer(name: str, email: str, team: str) -> tuple[bool, Any]:
    """Create a new engineer."""
    return _post("/api/engineers", {"name": name, "email": email, "team": team})
