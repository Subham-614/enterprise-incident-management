"""
Seed data script: populates the database with realistic test data.

Creates:
  - 5 engineers
  - 12 incidents with varied priorities, categories, statuses
  - Incidents demonstrating SLA breach (past deadline, not resolved)
  - Assigned and unassigned incidents
  - Comments on selected incidents

Usage:
    python seed_data.py
"""

import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

# Ensure the project root is on the path
BASE_DIR = str(Path(__file__).resolve().parent)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.database import SessionLocal, init_db
from app.models import Engineer, Incident, Comment

logger = logging.getLogger(__name__)


def seed(db: Session) -> None:
    """Insert all seed data into the database."""

    # ── Skip if data already exists ─────────────────────────────────────────────
    if db.query(Engineer).count() > 0:
        logger.info("Seed data already present. Skipping.")
        return

    now = datetime.now(timezone.utc)

    # ── Engineers ────────────────────────────────────────────────────────────────
    engineers = [
        Engineer(name="Alice Chen",    email="alice.chen@company.com",    team="Platform Engineering"),
        Engineer(name="Bob Martinez",  email="bob.martinez@company.com",  team="DevOps"),
        Engineer(name="Carol Smith",   email="carol.smith@company.com",   team="Database Administration"),
        Engineer(name="David Kumar",   email="david.kumar@company.com",   team="Network Operations"),
        Engineer(name="Eve Johnson",   email="eve.johnson@company.com",   team="Application Support"),
    ]
    db.add_all(engineers)
    db.flush()  # Assigns IDs before creating incidents

    alice, bob, carol, david, eve = engineers
    logger.info("Created %d engineers.", len(engineers))

    # ── Helper to create SLA deadline ────────────────────────────────────────────
    def sla_from_now(hours: int) -> datetime:
        return now + timedelta(hours=hours)

    def sla_past(hours: int) -> datetime:
        """Creates an SLA deadline that is already in the past (breached)."""
        return now - timedelta(hours=hours)

    # ── Incidents ────────────────────────────────────────────────────────────────
    incidents = [
        # 1. CRITICAL – OPEN (SLA breached – no engineer assigned)
        Incident(
            incident_code="INC-0001",
            title="Payment API returning 500 errors for all transactions",
            description=(
                "The payment gateway API is returning HTTP 500 for all incoming "
                "payment requests. Customers are unable to complete purchases. "
                "Issue started at 14:00 UTC. Affects all payment methods."
            ),
            priority="CRITICAL",
            category="PAYMENT",
            status="OPEN",
            reported_by="john.doe@company.com",
            sla_deadline=sla_past(5),  # SLA breached 1 hour ago
            created_at=now - timedelta(hours=9),
            updated_at=now - timedelta(hours=9),
        ),
        # 2. HIGH – IN_PROGRESS (assigned to Bob)
        Incident(
            incident_code="INC-0002",
            title="Login authentication failing for enterprise SSO users",
            description=(
                "Enterprise SSO users are receiving 'Authentication failed' errors "
                "when attempting to log in via SAML. Internal accounts are unaffected. "
                "Approximately 500 users are impacted."
            ),
            priority="HIGH",
            category="AUTHENTICATION",
            status="IN_PROGRESS",
            reported_by="helpdesk@company.com",
            assigned_to_id=bob.id,
            sla_deadline=sla_from_now(2),  # Still within SLA
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=4),
        ),
        # 3. CRITICAL – IN_PROGRESS (SLA breached – assigned to Alice)
        Incident(
            incident_code="INC-0003",
            title="Primary database connection pool exhausted",
            description=(
                "The primary PostgreSQL connection pool has hit its limit. "
                "Application servers are timing out when trying to acquire DB connections. "
                "Multiple services degraded. Failover to replica attempted but connection "
                "issues persist."
            ),
            priority="CRITICAL",
            category="DATABASE",
            status="IN_PROGRESS",
            reported_by="ops-team@company.com",
            assigned_to_id=alice.id,
            sla_deadline=sla_past(2),  # SLA breached
            created_at=now - timedelta(hours=7),
            updated_at=now - timedelta(hours=5),
        ),
        # 4. MEDIUM – OPEN (unassigned)
        Incident(
            incident_code="INC-0004",
            title="Customer dashboard loading slowly (>30 second load time)",
            description=(
                "The customer-facing analytics dashboard is taking over 30 seconds "
                "to load. Users are reporting timeouts. Likely caused by an unoptimised "
                "database query introduced in the latest deployment."
            ),
            priority="MEDIUM",
            category="PERFORMANCE",
            status="OPEN",
            reported_by="alice.chen@company.com",
            sla_deadline=sla_from_now(20),
            created_at=now - timedelta(hours=4),
            updated_at=now - timedelta(hours=4),
        ),
        # 5. HIGH – OPEN (SLA breached – unassigned)
        Incident(
            incident_code="INC-0005",
            title="Network connectivity lost between data centres",
            description=(
                "Inter-data-centre network link is down. Traffic between DC1 and DC2 "
                "is not routing correctly. Failover routes are active but latency has "
                "increased significantly. BGP session dropped at 10:30 UTC."
            ),
            priority="HIGH",
            category="NETWORK",
            status="OPEN",
            reported_by="network-mon@company.com",
            sla_deadline=sla_past(3),  # SLA breached
            created_at=now - timedelta(hours=11),
            updated_at=now - timedelta(hours=11),
        ),
        # 6. LOW – RESOLVED (assigned to Eve)
        Incident(
            incident_code="INC-0006",
            title="Email notification service sending duplicate alerts",
            description=(
                "The automated alert notification service is sending duplicate emails "
                "for the same event. Users are receiving 2–3 copies of each alert. "
                "No data loss; cosmetic/annoyance issue only."
            ),
            priority="LOW",
            category="APPLICATION",
            status="RESOLVED",
            reported_by="eve.johnson@company.com",
            assigned_to_id=eve.id,
            sla_deadline=sla_from_now(60),
            resolved_at=now - timedelta(hours=1),
            created_at=now - timedelta(hours=48),
            updated_at=now - timedelta(hours=1),
        ),
        # 7. CRITICAL – OPEN (SLA breached – assigned to David)
        Incident(
            incident_code="INC-0007",
            title="Application server cluster unresponsive — production down",
            description=(
                "All three application server nodes in the production cluster are "
                "unresponsive. Load balancer health checks failing. The service is "
                "completely unavailable. Initial investigation shows OOM errors in "
                "server logs. Customer-facing services are down."
            ),
            priority="CRITICAL",
            category="APPLICATION",
            status="OPEN",
            reported_by="sre-team@company.com",
            assigned_to_id=david.id,
            sla_deadline=sla_past(1),  # SLA breached
            created_at=now - timedelta(hours=5),
            updated_at=now - timedelta(hours=5),
        ),
        # 8. MEDIUM – IN_PROGRESS (assigned to Carol)
        Incident(
            incident_code="INC-0008",
            title="Database backup job failing nightly",
            description=(
                "The nightly automated database backup job has failed for the past "
                "three consecutive nights. Error logs show 'Disk quota exceeded' on "
                "the backup storage volume. Last successful backup was 72 hours ago."
            ),
            priority="MEDIUM",
            category="DATABASE",
            status="IN_PROGRESS",
            reported_by="carol.smith@company.com",
            assigned_to_id=carol.id,
            sla_deadline=sla_from_now(15),
            created_at=now - timedelta(hours=9),
            updated_at=now - timedelta(hours=2),
        ),
        # 9. HIGH – RESOLVED (assigned to Alice)
        Incident(
            incident_code="INC-0009",
            title="TLS certificate expired on payment subdomain",
            description=(
                "The TLS certificate for payments.company.com expired at midnight. "
                "Users are seeing browser security warnings. Payment flows are blocked. "
                "Certificate renewal initiated immediately."
            ),
            priority="HIGH",
            category="PAYMENT",
            status="RESOLVED",
            reported_by="security@company.com",
            assigned_to_id=alice.id,
            sla_deadline=sla_from_now(5),
            resolved_at=now - timedelta(hours=2),
            created_at=now - timedelta(hours=8),
            updated_at=now - timedelta(hours=2),
        ),
        # 10. LOW – CLOSED (assigned to Bob)
        Incident(
            incident_code="INC-0010",
            title="Log rotation not configured on application servers",
            description=(
                "Application server log files are not being rotated. Disk usage "
                "has grown to 85%. If unaddressed, disk exhaustion could occur within "
                "7 days. No immediate impact on service availability."
            ),
            priority="LOW",
            category="APPLICATION",
            status="CLOSED",
            reported_by="bob.martinez@company.com",
            assigned_to_id=bob.id,
            sla_deadline=sla_from_now(50),
            resolved_at=now - timedelta(hours=24),
            created_at=now - timedelta(days=3),
            updated_at=now - timedelta(hours=12),
        ),
        # 11. MEDIUM – OPEN (unassigned)
        Incident(
            incident_code="INC-0011",
            title="REST API rate limiter incorrectly blocking legitimate requests",
            description=(
                "The API gateway rate limiter is flagging legitimate partner API "
                "requests as abuse and returning HTTP 429. Rate limit thresholds appear "
                "to have been misconfigured during the last deployment. Partner "
                "integrations are impacted."
            ),
            priority="MEDIUM",
            category="APPLICATION",
            status="OPEN",
            reported_by="partner-support@company.com",
            sla_deadline=sla_from_now(22),
            created_at=now - timedelta(hours=2),
            updated_at=now - timedelta(hours=2),
        ),
        # 12. HIGH – IN_PROGRESS (SLA breached – assigned to Eve)
        Incident(
            incident_code="INC-0012",
            title="User account lockout affecting finance department",
            description=(
                "Multiple user accounts in the finance department have been locked out "
                "following a failed batch password synchronisation job. 15 users cannot "
                "log in. Payroll processing is blocked as a result."
            ),
            priority="HIGH",
            category="AUTHENTICATION",
            status="IN_PROGRESS",
            reported_by="finance-manager@company.com",
            assigned_to_id=eve.id,
            sla_deadline=sla_past(4),  # SLA breached
            created_at=now - timedelta(hours=12),
            updated_at=now - timedelta(hours=6),
        ),
    ]

    db.add_all(incidents)
    db.flush()
    logger.info("Created %d incidents.", len(incidents))

    # ── Comments ─────────────────────────────────────────────────────────────────
    comments = [
        Comment(
            incident_id=incidents[1].id,  # INC-0002
            engineer_id=bob.id,
            comment="Checked SAML configuration — IdP certificate appears to have expired. "
                    "Contacted IdP vendor for emergency renewal.",
            created_at=now - timedelta(hours=5),
        ),
        Comment(
            incident_id=incidents[1].id,  # INC-0002
            engineer_id=alice.id,
            comment="Cross-team update: Platform team confirmed no recent changes to "
                    "authentication middleware. Issue appears isolated to SAML path.",
            created_at=now - timedelta(hours=3),
        ),
        Comment(
            incident_id=incidents[2].id,  # INC-0003
            engineer_id=alice.id,
            comment="Increased connection pool limit from 100 to 200. Monitoring for "
                    "improvement. Root cause analysis underway.",
            created_at=now - timedelta(hours=6),
        ),
        Comment(
            incident_id=incidents[6].id,  # INC-0007
            engineer_id=david.id,
            comment="OOM killer logs confirm Java heap exhaustion. Scheduled restart "
                    "of all nodes. Memory profiling initiated.",
            created_at=now - timedelta(hours=4),
        ),
        Comment(
            incident_id=incidents[7].id,  # INC-0008
            engineer_id=carol.id,
            comment="Cleared 200 GB of old backups from storage volume. "
                    "Running tonight's backup job manually to verify fix.",
            created_at=now - timedelta(hours=1),
        ),
    ]

    db.add_all(comments)
    db.commit()
    logger.info("Created %d comments.", len(comments))
    logger.info("Seed data loaded successfully.")


def main():
    """Entry point for the seed script."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    logger.info("Initialising database...")
    init_db()

    db = SessionLocal()
    try:
        seed(db)
    except Exception as exc:
        logger.error("Seed failed: %s", exc)
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
