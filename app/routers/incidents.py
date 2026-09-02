"""
Incident router: thin route handlers that delegate to the service layer.
Handles all HTTP concerns (path params, query params, response codes).
"""

import logging
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    IncidentCreate,
    IncidentUpdate,
    IncidentResponse,
    AssignRequest,
    StatusChangeRequest,
    CommentCreate,
    CommentResponse,
    SLABreachedIncident,
    ResolveRequest,
)
from app.services.incident_service import IncidentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def get_service(db: Session = Depends(get_db)) -> IncidentService:
    """Dependency that provides a configured IncidentService."""
    return IncidentService(db)


# ─── CRUD Endpoints ─────────────────────────────────────────────────────────────

@router.post("", response_model=IncidentResponse, status_code=201)
def create_incident(payload: IncidentCreate, service: IncidentService = Depends(get_service)):
    """Create a new incident. SLA deadline is calculated automatically from priority."""
    return service.create_incident(payload)


@router.get("/sla-breached", response_model=List[SLABreachedIncident])
def get_sla_breached(service: IncidentService = Depends(get_service)):
    """
    Return all incidents that have exceeded their SLA deadline
    and are not yet resolved or closed.
    """
    incidents = service.get_sla_breached_incidents()
    result = []
    for inc in incidents:
        result.append(
            SLABreachedIncident(
                incident_code=inc.incident_code,
                title=inc.title,
                priority=inc.priority,
                status=inc.status,
                sla_deadline=inc.sla_deadline,
                assigned_to=inc.assigned_to.name if inc.assigned_to else None,
            )
        )
    return result


@router.get("", response_model=List[IncidentResponse])
def list_incidents(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    assigned_to: Optional[int] = None,
    search: Optional[str] = None,
    service: IncidentService = Depends(get_service),
):
    """
    List incidents with optional filters.
    Supports: status, priority, category, assigned_to (engineer ID), search (title/description).
    """
    return service.list_incidents(
        status=status,
        priority=priority,
        category=category,
        assigned_to=assigned_to,
        search=search,
    )


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: int, service: IncidentService = Depends(get_service)):
    """Retrieve a single incident by its ID."""
    return service.get_incident(incident_id)


@router.put("/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: int, payload: IncidentUpdate, service: IncidentService = Depends(get_service)
):
    """Partially update an incident's fields (title, description, priority, category)."""
    return service.update_incident(incident_id, payload)


@router.delete("/{incident_id}", status_code=204)
def delete_incident(incident_id: int, service: IncidentService = Depends(get_service)):
    """Permanently delete an incident and all its comments."""
    service.delete_incident(incident_id)


# ─── Workflow Endpoints ──────────────────────────────────────────────────────────

@router.post("/{incident_id}/assign", response_model=IncidentResponse)
def assign_incident(
    incident_id: int, payload: AssignRequest, service: IncidentService = Depends(get_service)
):
    """Assign an incident to a specific engineer."""
    return service.assign_incident(incident_id, payload)


@router.post("/{incident_id}/status", response_model=IncidentResponse)
def change_status(
    incident_id: int, payload: StatusChangeRequest, service: IncidentService = Depends(get_service)
):
    """
    Transition an incident to a new status.
    Invalid transitions are rejected with HTTP 400.
    """
    return service.change_status(incident_id, payload)


@router.post("/{incident_id}/resolve", response_model=IncidentResponse)
def resolve_incident(
    incident_id: int,
    payload: ResolveRequest = ResolveRequest(),
    service: IncidentService = Depends(get_service),
):
    """Resolve an incident. Records resolution timestamp automatically."""
    return service.resolve_incident(incident_id)


@router.post("/{incident_id}/comments", response_model=CommentResponse, status_code=201)
def add_comment(
    incident_id: int, payload: CommentCreate, service: IncidentService = Depends(get_service)
):
    """Add a comment to an incident from an engineer."""
    return service.add_comment(incident_id, payload)


@router.get("/{incident_id}/comments", response_model=List[CommentResponse])
def get_comments(incident_id: int, service: IncidentService = Depends(get_service)):
    """Return all comments for a given incident."""
    return service.get_comments(incident_id)
