"""
Dashboard router: returns aggregated incident statistics.
"""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DashboardStats
from app.services.incident_service import IncidentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardStats)
def get_dashboard(db: Session = Depends(get_db)):
    """
    Return aggregated incident statistics for the dashboard.
    Includes counts by status, priority, and SLA breach status.
    """
    service = IncidentService(db)
    stats = service.get_dashboard_stats()
    logger.info("Dashboard stats retrieved: %s total incidents.", stats.total_incidents)
    return stats
