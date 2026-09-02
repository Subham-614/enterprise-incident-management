"""
Engineer router: thin handlers for engineer management endpoints.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import EngineerCreate, EngineerResponse
from app.services.incident_service import EngineerService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/engineers", tags=["Engineers"])


def get_service(db: Session = Depends(get_db)) -> EngineerService:
    """Dependency that provides a configured EngineerService."""
    return EngineerService(db)


@router.post("", response_model=EngineerResponse, status_code=201)
def create_engineer(payload: EngineerCreate, service: EngineerService = Depends(get_service)):
    """Create a new engineer. Email must be unique."""
    return service.create_engineer(
        name=payload.name,
        email=str(payload.email),
        team=payload.team,
    )


@router.get("", response_model=List[EngineerResponse])
def list_engineers(service: EngineerService = Depends(get_service)):
    """Return all engineers sorted by name."""
    return service.list_engineers()


@router.get("/{engineer_id}", response_model=EngineerResponse)
def get_engineer(engineer_id: int, service: EngineerService = Depends(get_service)):
    """Retrieve a single engineer by ID."""
    return service.get_engineer(engineer_id)
