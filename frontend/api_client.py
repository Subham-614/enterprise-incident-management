"""
API client for the Enterprise Incident Management System.
All communication with the FastAPI backend goes through this module.
No other Streamlit file should make direct HTTP requests.
"""

import os
import logging
from typing import Optional

import requests

logger = logging.getLogger(__name__)

BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
TIMEOUT = 10  # seconds


def _get(endpoint: str, params: dict = None) -> tuple[bool, any]:
    """
    Make a GET request. Returns (success: bool, data: dict | str).
    Handles connection errors and unexpected status codes gracefully.
    """
    try:
        resp = requests.get(f"{BASE_URL}{endpoint}", params=params, timeout=TIMEOUT)
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_error(resp)
    except requests.exceptions.ConnectionError:
        return False, "Unable to connect to the backend. Please make sure the FastAPI server is running on http://127.0.0.1:8000."
    except requests.exceptions.Timeout:
        return False, "The request timed out. The backend may be overloaded."
    except Exception as exc:
        logger.error("Unexpected error in GET %s: %s", endpoint, exc)
        return False, f"An unexpected error occurred: {exc}"


def _post(endpoint: str, payload: dict = None) -> tuple[bool, any]:
    """
    Make a POST request. Returns (success: bool, data: dict | str).
    """
    try:
        resp = requests.post(f"{BASE_URL}{endpoint}", json=payload or {}, timeout=TIMEOUT)
        if resp.status_code in (200, 201):
            return True, resp.json()
        return False, _extract_error(resp)
    except requests.exceptions.ConnectionError:
        return False, "Unable to connect to the backend. Please make sure the FastAPI server is running on http://127.0.0.1:8000."
    except requests.exceptions.Timeout:
        return False, "The request timed out. The backend may be overloaded."
    except Exception as exc:
        logger.error("Unexpected error in POST %s: %s", endpoint, exc)
        return False, f"An unexpected error occurred: {exc}"


def _put(endpoint: str, payload: dict) -> tuple[bool, any]:
    """Make a PUT request."""
    try:
        resp = requests.put(f"{BASE_URL}{endpoint}", json=payload, timeout=TIMEOUT)
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_error(resp)
    except requests.exceptions.ConnectionError:
        return False, "Unable to connect to the backend. Please make sure the FastAPI server is running on http://127.0.0.1:8000."
    except Exception as exc:
        return False, f"An unexpected error occurred: {exc}"


def _delete(endpoint: str) -> tuple[bool, str]:
    """Make a DELETE request."""
    try:
        resp = requests.delete(f"{BASE_URL}{endpoint}", timeout=TIMEOUT)
        if resp.status_code == 204:
            return True, "Deleted successfully."
        return False, _extract_error(resp)
    except requests.exceptions.ConnectionError:
        return False, "Unable to connect to the backend. Please make sure the FastAPI server is running on http://127.0.0.1:8000."
    except Exception as exc:
        return False, f"An unexpected error occurred: {exc}"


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

def get_dashboard() -> tuple[bool, any]:
    """Retrieve aggregated dashboard statistics."""
    return _get("/api/dashboard")


# ─── Incidents ───────────────────────────────────────────────────────────────────

def get_incidents(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
) -> tuple[bool, any]:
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


def get_incident(incident_id: int) -> tuple[bool, any]:
    """Retrieve a single incident by ID."""
    return _get(f"/api/incidents/{incident_id}")


def create_incident(
    title: str,
    description: str,
    priority: str,
    category: str,
    reported_by: str,
) -> tuple[bool, any]:
    """Create a new incident."""
    return _post("/api/incidents", {
        "title": title,
        "description": description,
        "priority": priority,
        "category": category,
        "reported_by": reported_by,
    })


def update_incident(incident_id: int, fields: dict) -> tuple[bool, any]:
    """Partially update an incident's fields."""
    return _put(f"/api/incidents/{incident_id}", fields)


def delete_incident(incident_id: int) -> tuple[bool, str]:
    """Delete an incident by ID."""
    return _delete(f"/api/incidents/{incident_id}")


def assign_incident(incident_id: int, engineer_id: int) -> tuple[bool, any]:
    """Assign an incident to an engineer."""
    return _post(f"/api/incidents/{incident_id}/assign", {"engineer_id": engineer_id})


def change_status(incident_id: int, new_status: str) -> tuple[bool, any]:
    """Change the status of an incident."""
    return _post(f"/api/incidents/{incident_id}/status", {"new_status": new_status})


def add_comment(incident_id: int, engineer_id: int, comment: str) -> tuple[bool, any]:
    """Add a comment to an incident."""
    return _post(f"/api/incidents/{incident_id}/comments", {
        "engineer_id": engineer_id,
        "comment": comment,
    })


def get_comments(incident_id: int) -> tuple[bool, any]:
    """Retrieve all comments for an incident."""
    return _get(f"/api/incidents/{incident_id}/comments")


def resolve_incident(incident_id: int) -> tuple[bool, any]:
    """Resolve an incident."""
    return _post(f"/api/incidents/{incident_id}/resolve")


def get_sla_breached() -> tuple[bool, any]:
    """Retrieve all SLA-breached incidents."""
    return _get("/api/incidents/sla-breached")


# ─── Engineers ───────────────────────────────────────────────────────────────────

def get_engineers() -> tuple[bool, any]:
    """Retrieve all engineers."""
    return _get("/api/engineers")


def get_engineer(engineer_id: int) -> tuple[bool, any]:
    """Retrieve a single engineer by ID."""
    return _get(f"/api/engineers/{engineer_id}")


def create_engineer(name: str, email: str, team: str) -> tuple[bool, any]:
    """Create a new engineer."""
    return _post("/api/engineers", {"name": name, "email": email, "team": team})
