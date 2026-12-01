"""
Service layer containing all business logic for incidents.

Responsibilities:
- SLA deadline calculation
- Status transition validation
- Incident creation orchestration
- Assignment and resolution logic
- Dashboard aggregation
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Incident, Engineer, Comment
from app.schemas import (
    IncidentCreate,
    IncidentUpdate,
    AssignRequest,
    StatusChangeRequest,
    CommentCreate,
    DashboardStats,
    Priority,
    Status,
)
from app.repositories.incident_repository import (
    IncidentRepository,
    EngineerRepository,
    CommentRepository,
)

logger = logging.getLogger(__name__)


# ─── SLA Configuration ──────────────────────────────────────────────────────────

SLA_HOURS: dict[str, int] = {
    Priority.CRITICAL.value: 4,
    Priority.HIGH.value: 8,
    Priority.MEDIUM.value: 24,
    Priority.LOW.value: 72,
}

# Valid status transitions: current_status → set of allowed next statuses
VALID_TRANSITIONS: dict[str, set[str]] = {
    Status.OPEN.value: {Status.IN_PROGRESS.value},
    Status.IN_PROGRESS.value: {Status.RESOLVED.value},
    Status.RESOLVED.value: {Status.CLOSED.value, Status.OPEN.value},
    Status.CLOSED.value: set(),  # Terminal state
}


class IncidentService:
    """
    Orchestrates incident lifecycle business logic.
    Delegates data access to repository classes.
    """

    def __init__(self, db: Session):
        self.incident_repo = IncidentRepository(db)
        self.engineer_repo = EngineerRepository(db)
        self.comment_repo = CommentRepository(db)

    # ─── SLA Calculation ────────────────────────────────────────────────────────

    def _calculate_sla_deadline(self, priority: Priority | str) -> datetime:
        """Return the SLA deadline based on the incident priority."""
        priority_val = priority.value if isinstance(priority, Priority) else priority
        hours = SLA_HOURS.get(priority_val, 24)
        return datetime.now(timezone.utc) + timedelta(hours=hours)

    def _is_sla_breached(self, incident: Incident) -> bool:
        """Check whether an incident has exceeded its SLA deadline."""
        now = datetime.now(timezone.utc)
        deadline = incident.sla_deadline
        # Normalize to UTC if naive datetime stored in DB
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return now > deadline and incident.status not in ("RESOLVED", "CLOSED")

    # ─── Status Transition Validation ───────────────────────────────────────────

    def _validate_transition(self, current_status: str, new_status: Status | str) -> str:
        """
        Enforce allowed status transitions.
        Raises HTTP 400 if the transition is not permitted.
        Returns the normalized target status string.
        """
        target = new_status.value if isinstance(new_status, Status) else new_status
        allowed = VALID_TRANSITIONS.get(current_status, set())
        if target not in allowed:
            logger.warning(
                "Invalid status transition attempted: %s → %s", current_status, target
            )
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid status transition: {current_status} → {target}. "
                    f"Allowed transitions from {current_status}: {sorted(allowed) or 'none'}."
                ),
            )
        return target

    # ─── Incident CRUD ───────────────────────────────────────────────────────────

    def create_incident(self, payload: IncidentCreate) -> Incident:
        """
        Create a new incident with an auto-generated code and SLA deadline.
        """
        incident_code = self.incident_repo.get_next_incident_code()
        sla_deadline = self._calculate_sla_deadline(payload.priority)

        incident_data = {
            "incident_code": incident_code,
            "title": payload.title,
            "description": payload.description,
            "priority": payload.priority.value,
            "category": payload.category.value,
            "status": Status.OPEN.value,
            "reported_by": payload.reported_by,
            "sla_deadline": sla_deadline,
        }

        incident = self.incident_repo.create(incident_data)
        logger.info(
            "Incident %s created | Priority: %s | Category: %s | SLA: %s",
            incident.incident_code,
            incident.priority,
            incident.category,
            incident.sla_deadline.isoformat(),
        )
        return incident

    def get_incident(self, incident_id: int) -> Incident:
        """Retrieve an incident by ID, raising 404 if not found."""
        incident = self.incident_repo.get_by_id(incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail=f"Incident with ID {incident_id} not found.")
        return incident

    def list_incidents(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        assigned_to: Optional[int] = None,
        search: Optional[str] = None,
    ) -> List[Incident]:
        """Return a filtered list of incidents."""
        return self.incident_repo.get_all(
            status=status,
            priority=priority,
            category=category,
            assigned_to=assigned_to,
            search=search,
        )

    def update_incident(self, incident_id: int, payload: IncidentUpdate) -> Incident:
        """Apply a partial update to an incident's editable fields."""
        incident = self.get_incident(incident_id)
        update_data = payload.model_dump(exclude_unset=True, mode="json")
        updated = self.incident_repo.update(incident, update_data)
        logger.info("Incident %s updated. Fields changed: %s", incident.incident_code, list(update_data.keys()))
        return updated

    def delete_incident(self, incident_id: int) -> None:
        """Delete an incident by ID."""
        incident = self.get_incident(incident_id)
        code = incident.incident_code
        self.incident_repo.delete(incident)
        logger.info("Incident %s deleted.", code)

    # ─── Workflow Operations ─────────────────────────────────────────────────────

    def assign_incident(self, incident_id: int, payload: AssignRequest) -> Incident:
        """Assign an incident to an engineer, validating the engineer exists."""
        incident = self.get_incident(incident_id)

        engineer = self.engineer_repo.get_by_id(payload.engineer_id)
        if not engineer:
            logger.warning(
                "Assignment failed for incident %s: engineer ID %s not found.",
                incident.incident_code,
                payload.engineer_id,
            )
            raise HTTPException(
                status_code=400,
                detail=f"Cannot assign incident: engineer with ID {payload.engineer_id} does not exist.",
            )

        updated = self.incident_repo.update(incident, {"assigned_to_id": engineer.id})
        logger.info(
            "Incident %s assigned to engineer '%s' (ID: %s).",
            incident.incident_code,
            engineer.name,
            engineer.id,
        )
        return updated

    def change_status(self, incident_id: int, payload: StatusChangeRequest) -> Incident:
        """Transition an incident to a new status, enforcing business rules."""
        incident = self.get_incident(incident_id)
        old_status = incident.status
        target_status = self._validate_transition(old_status, payload.new_status)

        update_fields: dict = {"status": target_status}
        if target_status == Status.RESOLVED.value:
            update_fields["resolved_at"] = datetime.now(timezone.utc)
        elif target_status == Status.OPEN.value:
            update_fields["resolved_at"] = None

        updated = self.incident_repo.update(incident, update_fields)
        logger.info(
            "Incident %s status changed: %s → %s",
            incident.incident_code,
            old_status,
            target_status,
        )
        return updated

    def resolve_incident(self, incident_id: int) -> Incident:
        """
        Resolve an incident by moving it to RESOLVED status
        and recording the resolution timestamp.
        """
        incident = self.get_incident(incident_id)
        self._validate_transition(incident.status, Status.RESOLVED)

        now = datetime.now(timezone.utc)
        updated = self.incident_repo.update(
            incident,
            {"status": Status.RESOLVED.value, "resolved_at": now},
        )
        logger.info(
            "Incident %s resolved at %s.", incident.incident_code, now.isoformat()
        )
        return updated

    def add_comment(self, incident_id: int, payload: CommentCreate) -> Comment:
        """Add a comment to an incident, validating both IDs exist."""
        incident = self.get_incident(incident_id)

        engineer = self.engineer_repo.get_by_id(payload.engineer_id)
        if not engineer:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot add comment: engineer with ID {payload.engineer_id} does not exist.",
            )

        comment_data = {
            "incident_id": incident_id,
            "engineer_id": payload.engineer_id,
            "comment": payload.comment,
        }
        comment = self.comment_repo.create(comment_data)
        logger.info(
            "Comment added to incident %s by engineer '%s'.",
            incident.incident_code,
            engineer.name,
        )
        return comment

    def get_comments(self, incident_id: int) -> List[Comment]:
        """Return all comments for a given incident."""
        self.get_incident(incident_id)  # Validates incident exists
        return self.comment_repo.get_by_incident(incident_id)

    # ─── SLA ────────────────────────────────────────────────────────────────────

    def get_sla_breached_incidents(self) -> List[Incident]:
        """Return all incidents that have exceeded their SLA deadline."""
        return self.incident_repo.get_sla_breached()

    # ─── Dashboard ──────────────────────────────────────────────────────────────

    def get_dashboard_stats(self) -> DashboardStats:
        """Aggregate incident counts for the dashboard summary."""
        return DashboardStats(
            total_incidents=self.incident_repo.count_total(),
            open_incidents=self.incident_repo.count_by_status(Status.OPEN.value),
            in_progress_incidents=self.incident_repo.count_by_status(Status.IN_PROGRESS.value),
            resolved_incidents=self.incident_repo.count_by_status(Status.RESOLVED.value),
            closed_incidents=self.incident_repo.count_by_status(Status.CLOSED.value),
            critical_incidents=self.incident_repo.count_by_priority(Priority.CRITICAL.value),
            high_priority_incidents=self.incident_repo.count_by_priority(Priority.HIGH.value),
            sla_breached_incidents=self.incident_repo.count_sla_breached(),
        )


class EngineerService:
    """Handles engineer creation and retrieval."""

    def __init__(self, db: Session):
        self.engineer_repo = EngineerRepository(db)

    def create_engineer(self, name: str, email: str, team: str) -> Engineer:
        """Create a new engineer, rejecting duplicate email addresses."""
        existing = self.engineer_repo.get_by_email(email)
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"An engineer with email '{email}' already exists.",
            )
        engineer = self.engineer_repo.create({"name": name, "email": email, "team": team})
        logger.info("Engineer '%s' (%s) created for team '%s'.", name, email, team)
        return engineer

    def get_engineer(self, engineer_id: int) -> Engineer:
        """Retrieve engineer by ID, raising 404 if not found."""
        engineer = self.engineer_repo.get_by_id(engineer_id)
        if not engineer:
            raise HTTPException(status_code=404, detail=f"Engineer with ID {engineer_id} not found.")
        return engineer

    def list_engineers(self) -> List[Engineer]:
        """Return all engineers."""
        return self.engineer_repo.get_all()
