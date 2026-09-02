"""
SQLAlchemy ORM models representing database tables.
Kept separate from Pydantic schemas to maintain clear layer boundaries.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class Engineer(Base):
    """Represents a support engineer who can be assigned to incidents."""

    __tablename__ = "engineers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    team = Column(String(100), nullable=False)

    # Relationship: one engineer → many incidents
    incidents = relationship("Incident", back_populates="assigned_to", foreign_keys="Incident.assigned_to_id")
    comments = relationship("Comment", back_populates="engineer")


class Incident(Base):
    """Represents an IT/business incident tracked by the system."""

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_code = Column(String(20), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False)        # CRITICAL, HIGH, MEDIUM, LOW
    category = Column(String(30), nullable=False)        # APPLICATION, DATABASE, etc.
    status = Column(String(20), nullable=False, default="OPEN")
    reported_by = Column(String(150), nullable=False)
    assigned_to_id = Column(Integer, ForeignKey("engineers.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    sla_deadline = Column(DateTime, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Relationship: one engineer → many incidents
    assigned_to = relationship("Engineer", back_populates="incidents", foreign_keys=[assigned_to_id])
    comments = relationship("Comment", back_populates="incident", cascade="all, delete-orphan")


class Comment(Base):
    """Represents a comment added to an incident by an engineer."""

    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"), nullable=False)
    engineer_id = Column(Integer, ForeignKey("engineers.id"), nullable=False)
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    incident = relationship("Incident", back_populates="comments")
    engineer = relationship("Engineer", back_populates="comments")
