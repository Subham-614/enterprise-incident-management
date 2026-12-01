"""
Pydantic schemas for request/response validation and serialization.
Kept separate from SQLAlchemy models to maintain clean API boundaries.
"""

from datetime import datetime
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ─── Enums ─────────────────────────────────────────────────────────────────────

class Priority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class Status(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class Category(str, Enum):
    APPLICATION = "APPLICATION"
    DATABASE = "DATABASE"
    NETWORK = "NETWORK"
    PAYMENT = "PAYMENT"
    AUTHENTICATION = "AUTHENTICATION"
    PERFORMANCE = "PERFORMANCE"
    OTHER = "OTHER"


# ─── Engineer Schemas ───────────────────────────────────────────────────────────

class EngineerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=2, max_length=100, description="Full name of the engineer")
    email: EmailStr = Field(..., description="Unique email address")
    team: str = Field(..., min_length=2, max_length=100, description="Team name (e.g. Platform, DevOps)")


class EngineerResponse(BaseModel):
    id: int
    name: str
    email: str
    team: str

    model_config = {"from_attributes": True}


# ─── Incident Schemas ───────────────────────────────────────────────────────────

class IncidentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=5, max_length=200, description="Short summary of the incident")
    description: str = Field(..., min_length=10, max_length=2000, description="Detailed description of the incident")
    priority: Priority
    category: Category
    reported_by: str = Field(..., min_length=2, max_length=150, description="Name or email of the reporter")


class IncidentUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Optional[str] = Field(None, min_length=5, max_length=200)
    description: Optional[str] = Field(None, min_length=10, max_length=2000)
    priority: Optional[Priority] = None
    category: Optional[Category] = None
    reported_by: Optional[str] = Field(None, min_length=2, max_length=150)


class IncidentResponse(BaseModel):
    id: int
    incident_code: str
    title: str
    description: str
    priority: str
    category: str
    status: str
    reported_by: str
    assigned_to: Optional[EngineerResponse] = None
    created_at: datetime
    updated_at: datetime
    sla_deadline: datetime
    resolved_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SLABreachedIncident(BaseModel):
    incident_code: str
    title: str
    priority: str
    status: str
    sla_deadline: datetime
    assigned_to: Optional[str] = None  # Engineer name, if assigned

    model_config = {"from_attributes": True}


# ─── Workflow Schemas ───────────────────────────────────────────────────────────

class AssignRequest(BaseModel):
    engineer_id: int = Field(..., description="ID of the engineer to assign")


class StatusChangeRequest(BaseModel):
    new_status: Status = Field(..., description="Target status for the incident")


class ResolveRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    resolution_notes: Optional[str] = Field(None, max_length=1000, description="Optional resolution summary")


# ─── Comment Schemas ───────────────────────────────────────────────────────────

class CommentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    engineer_id: int = Field(..., description="ID of the commenting engineer")
    comment: str = Field(..., min_length=1, max_length=2000, description="Comment text")


class CommentResponse(BaseModel):
    id: int
    incident_id: int
    engineer_id: int
    comment: str
    created_at: datetime
    engineer: Optional[EngineerResponse] = None

    model_config = {"from_attributes": True}


# ─── Dashboard Schemas ─────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_incidents: int
    open_incidents: int
    in_progress_incidents: int
    resolved_incidents: int
    closed_incidents: int
    critical_incidents: int
    high_priority_incidents: int
    sla_breached_incidents: int
