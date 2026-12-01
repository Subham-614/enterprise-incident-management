"""
Repository layer for all database operations.
Keeps SQL/ORM queries out of route handlers and service logic.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models import Incident, Engineer, Comment

logger = logging.getLogger(__name__)


class IncidentRepository:
    """
    Handles all database operations for incidents.
    Encapsulates query logic so the service layer stays free of ORM details.
    """

    def __init__(self, db: Session):
        self.db = db

    def get_next_incident_code(self) -> str:
        """Generate the next sequential INC-XXXX code without colliding with existing codes."""
        last = self.db.query(Incident).order_by(Incident.id.desc()).first()
        max_num = 0 if last is None else last.id
        for (code,) in self.db.query(Incident.incident_code).all():
            match = re.fullmatch(r"INC-(\d+)", code or "")
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f"INC-{max_num + 1:04d}"

    def create(self, incident_data: dict) -> Incident:
        """Persist a new incident to the database."""
        incident = Incident(**incident_data)
        self.db.add(incident)
        self.db.commit()
        self.db.refresh(incident)
        logger.info("Incident %s created in database.", incident.incident_code)
        return incident

    def get_by_id(self, incident_id: int) -> Optional[Incident]:
        """Retrieve a single incident by its primary key."""
        return self.db.query(Incident).filter(Incident.id == incident_id).first()

    def get_all(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        assigned_to: Optional[int] = None,
        search: Optional[str] = None,
    ) -> List[Incident]:
        """
        Retrieve incidents with optional filters.
        Supports filtering by status, priority, category, assigned engineer,
        and a free-text search across title and description.
        """
        query = self.db.query(Incident)

        if status:
            query = query.filter(Incident.status == status)
        if priority:
            query = query.filter(Incident.priority == priority)
        if category:
            query = query.filter(Incident.category == category)
        if assigned_to is not None:
            query = query.filter(Incident.assigned_to_id == assigned_to)
        if search:
            pattern = f"%{search}%"
            query = query.filter(
                or_(
                    Incident.title.ilike(pattern),
                    Incident.description.ilike(pattern),
                )
            )

        return query.order_by(Incident.created_at.desc()).all()

    def update(self, incident: Incident, update_data: dict) -> Incident:
        """Apply a partial update to an existing incident."""
        for key, value in update_data.items():
            setattr(incident, key, value)
        incident.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(incident)
        # Expire the cached relationship so it is re-fetched on next access
        self.db.expire(incident, ["assigned_to"])
        return incident

    def delete(self, incident: Incident) -> None:
        """Delete an incident (and its comments via cascade)."""
        self.db.delete(incident)
        self.db.commit()
        logger.info("Incident %s deleted.", incident.incident_code)

    def get_sla_breached(self) -> List[Incident]:
        """Return incidents past their SLA deadline that are not resolved/closed."""
        now = datetime.now(timezone.utc)
        return (
            self.db.query(Incident)
            .filter(
                Incident.sla_deadline < now,
                Incident.status.notin_(["RESOLVED", "CLOSED"]),
            )
            .order_by(Incident.sla_deadline.asc())
            .all()
        )

    def count_by_status(self, status: str) -> int:
        """Count incidents with the given status."""
        return self.db.query(Incident).filter(Incident.status == status).count()

    def count_by_priority(self, priority: str) -> int:
        """Count incidents with the given priority."""
        return self.db.query(Incident).filter(Incident.priority == priority).count()

    def count_total(self) -> int:
        """Count all incidents."""
        return self.db.query(Incident).count()

    def count_sla_breached(self) -> int:
        """Count incidents that have breached their SLA."""
        return len(self.get_sla_breached())


class EngineerRepository:
    """Handles all database operations for engineers."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, engineer_data: dict) -> Engineer:
        """Persist a new engineer."""
        engineer = Engineer(**engineer_data)
        self.db.add(engineer)
        self.db.commit()
        self.db.refresh(engineer)
        logger.info("Engineer '%s' created.", engineer.name)
        return engineer

    def get_by_id(self, engineer_id: int) -> Optional[Engineer]:
        """Retrieve a single engineer by ID."""
        return self.db.query(Engineer).filter(Engineer.id == engineer_id).first()

    def get_by_email(self, email: str) -> Optional[Engineer]:
        """Retrieve an engineer by email address."""
        return self.db.query(Engineer).filter(Engineer.email == email).first()

    def get_all(self) -> List[Engineer]:
        """Return all engineers ordered by name."""
        return self.db.query(Engineer).order_by(Engineer.name).all()


class CommentRepository:
    """Handles all database operations for comments."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, comment_data: dict) -> Comment:
        """Persist a new comment."""
        comment = Comment(**comment_data)
        self.db.add(comment)
        self.db.commit()
        self.db.refresh(comment)
        logger.info("Comment added to incident ID %s.", comment.incident_id)
        return comment

    def get_by_incident(self, incident_id: int) -> List[Comment]:
        """Return all comments for a given incident, oldest first."""
        return (
            self.db.query(Comment)
            .filter(Comment.incident_id == incident_id)
            .order_by(Comment.created_at.asc())
            .all()
        )
