"""
Tests for the incident API endpoints.
Covers CRUD, workflow operations, SLA breach detection, and error cases.
"""

import pytest
from datetime import datetime, timedelta, timezone


# ─── Helper functions ───────────────────────────────────────────────────────────

def create_engineer(client, name="Test Engineer", email="test@company.com", team="QA"):
    """Create a test engineer and return the response JSON."""
    resp = client.post("/api/engineers", json={"name": name, "email": email, "team": team})
    assert resp.status_code == 201, f"Engineer creation failed: {resp.text}"
    return resp.json()


def create_incident(client, overrides=None):
    """Create an incident with default data, optionally overriding fields."""
    payload = {
        "title": "Payment gateway returning 500 errors",
        "description": "All payment requests are failing with HTTP 500 internally.",
        "priority": "HIGH",
        "category": "PAYMENT",
        "reported_by": "ops@company.com",
    }
    if overrides:
        payload.update(overrides)
    resp = client.post("/api/incidents", json=payload)
    assert resp.status_code == 201, f"Incident creation failed: {resp.text}"
    return resp.json()


# ─── 1. Create Incident ─────────────────────────────────────────────────────────

class TestCreateIncident:
    def test_create_incident_success(self, client):
        """A valid incident should be created with auto-generated code and SLA deadline."""
        resp = client.post("/api/incidents", json={
            "title": "Database connection timeout affecting all services",
            "description": "The primary database is timing out on all queries. Services degraded.",
            "priority": "CRITICAL",
            "category": "DATABASE",
            "reported_by": "alice@company.com",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["incident_code"].startswith("INC-")
        assert data["status"] == "OPEN"
        assert data["priority"] == "CRITICAL"
        assert data["sla_deadline"] is not None

    def test_create_incident_sla_deadline_set(self, client):
        """SLA deadline should be approximately 8 hours from now for HIGH priority."""
        resp = client.post("/api/incidents", json={
            "title": "Network connectivity lost between datacentres",
            "description": "Inter-DC link down, BGP session dropped at 10:30 UTC.",
            "priority": "HIGH",
            "category": "NETWORK",
            "reported_by": "network@company.com",
        })
        assert resp.status_code == 201
        data = resp.json()
        deadline_str = data["sla_deadline"]
        # Parse deadline — may be naive (no Z/offset) when stored in SQLite
        try:
            deadline = datetime.fromisoformat(deadline_str.replace("Z", "+00:00"))
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
        except ValueError:
            deadline = datetime.fromisoformat(deadline_str).replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        diff_hours = (deadline - now).total_seconds() / 3600
        assert 7 <= diff_hours <= 9, f"Expected ~8h SLA for HIGH priority, got {diff_hours:.2f}h"

    def test_create_incident_missing_title(self, client):
        """Missing required field should return HTTP 422."""
        resp = client.post("/api/incidents", json={
            "description": "Some description here that is long enough.",
            "priority": "LOW",
            "category": "OTHER",
            "reported_by": "user@company.com",
        })
        assert resp.status_code == 422

    def test_create_incident_title_too_short(self, client):
        """Title shorter than min_length should return HTTP 422."""
        resp = client.post("/api/incidents", json={
            "title": "Hi",  # less than 5 chars
            "description": "Some description here that is long enough.",
            "priority": "LOW",
            "category": "OTHER",
            "reported_by": "user@company.com",
        })
        assert resp.status_code == 422

    def test_create_incident_invalid_priority(self, client):
        """Invalid priority value should return HTTP 422."""
        resp = client.post("/api/incidents", json={
            "title": "Valid incident title here",
            "description": "Valid description that is long enough for the field.",
            "priority": "URGENT",  # not a valid enum
            "category": "OTHER",
            "reported_by": "user@company.com",
        })
        assert resp.status_code == 422

    def test_incident_codes_sequential(self, client):
        """Each new incident should receive the next sequential code."""
        inc1 = create_incident(client)
        inc2 = create_incident(client, overrides={"title": "Second incident for test"})
        assert inc1["incident_code"] == "INC-0001"
        assert inc2["incident_code"] == "INC-0002"


# ─── 2. Retrieve Incident ───────────────────────────────────────────────────────

class TestRetrieveIncident:
    def test_get_incident_by_id(self, client):
        """Should retrieve a created incident by its ID."""
        created = create_incident(client)
        resp = client.get(f"/api/incidents/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["incident_code"] == created["incident_code"]

    def test_get_incident_not_found(self, client):
        """Should return HTTP 404 for a non-existent incident ID."""
        resp = client.get("/api/incidents/99999")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    def test_list_all_incidents(self, client):
        """Should return a list containing all created incidents."""
        create_incident(client)
        create_incident(client, overrides={"title": "Second distinct incident title"})
        resp = client.get("/api/incidents")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_incidents_by_status(self, client):
        """Filtering by status should return only matching incidents."""
        create_incident(client)
        resp = client.get("/api/incidents?status=OPEN")
        data = resp.json()
        assert all(i["status"] == "OPEN" for i in data)

    def test_filter_incidents_by_priority(self, client):
        """Filtering by priority should return only matching incidents."""
        create_incident(client)
        create_incident(client, overrides={"title": "Low priority test incident here", "priority": "LOW"})
        resp = client.get("/api/incidents?priority=HIGH")
        data = resp.json()
        assert all(i["priority"] == "HIGH" for i in data)
        assert len(data) == 1

    def test_search_incidents(self, client):
        """Search should match incidents by title keyword — only the payment incident."""
        create_incident(client, overrides={
            "title": "Payment API is completely broken",
            "description": "The payment endpoint returns 500 errors consistently.",
        })
        create_incident(client, overrides={
            "title": "Network outage in data centre",
            "description": "BGP session dropped. No service impact on billing.",
        })
        resp = client.get("/api/incidents?search=payment")
        data = resp.json()
        assert len(data) == 1
        assert "payment" in data[0]["title"].lower()


# ─── 3. Update Incident ─────────────────────────────────────────────────────────

class TestUpdateIncident:
    def test_update_incident_title(self, client):
        """Should update only the fields provided in the request."""
        incident = create_incident(client)
        resp = client.put(f"/api/incidents/{incident['id']}", json={
            "title": "Updated incident title after investigation"
        })
        assert resp.status_code == 200
        assert resp.json()["title"] == "Updated incident title after investigation"

    def test_update_incident_priority(self, client):
        """Updating priority should not affect other fields."""
        incident = create_incident(client)
        resp = client.put(f"/api/incidents/{incident['id']}", json={"priority": "CRITICAL"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["priority"] == "CRITICAL"
        assert data["title"] == incident["title"]  # unchanged

    def test_update_nonexistent_incident(self, client):
        """Updating a non-existent incident should return HTTP 404."""
        resp = client.put("/api/incidents/99999", json={"title": "Does not matter at all"})
        assert resp.status_code == 404


# ─── 4. Delete Incident ─────────────────────────────────────────────────────────

class TestDeleteIncident:
    def test_delete_incident(self, client):
        """Deleted incident should no longer be retrievable."""
        incident = create_incident(client)
        del_resp = client.delete(f"/api/incidents/{incident['id']}")
        assert del_resp.status_code == 204

        get_resp = client.get(f"/api/incidents/{incident['id']}")
        assert get_resp.status_code == 404

    def test_delete_nonexistent_incident(self, client):
        """Deleting a non-existent incident should return HTTP 404."""
        resp = client.delete("/api/incidents/99999")
        assert resp.status_code == 404


# ─── 5. Assign Engineer ─────────────────────────────────────────────────────────

class TestAssignEngineer:
    def test_assign_engineer_success(self, client):
        """Should assign an engineer and return HTTP 200."""
        incident = create_incident(client)
        engineer = create_engineer(client)
        resp = client.post(f"/api/incidents/{incident['id']}/assign", json={
            "engineer_id": engineer["id"]
        })
        assert resp.status_code == 200
        # Verify the assignment took effect by fetching the incident
        get_resp = client.get(f"/api/incidents/{incident['id']}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["assigned_to"] is not None
        assert data["assigned_to"]["id"] == engineer["id"]
        assert data["assigned_to"]["name"] == engineer["name"]

    def test_assign_nonexistent_engineer(self, client):
        """Assigning to a non-existent engineer should return HTTP 400."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/assign", json={
            "engineer_id": 99999
        })
        assert resp.status_code == 400
        assert "engineer" in resp.json()["detail"].lower()

    def test_assign_to_nonexistent_incident(self, client):
        """Assigning to a non-existent incident should return HTTP 404."""
        engineer = create_engineer(client)
        resp = client.post("/api/incidents/99999/assign", json={"engineer_id": engineer["id"]})
        assert resp.status_code == 404


# ─── 6. Change Status ───────────────────────────────────────────────────────────

class TestChangeStatus:
    def test_valid_status_transition(self, client):
        """OPEN → IN_PROGRESS is a valid transition."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={
            "new_status": "IN_PROGRESS"
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "IN_PROGRESS"

    def test_invalid_status_transition(self, client):
        """OPEN → CLOSED is not allowed and should return HTTP 400."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={
            "new_status": "CLOSED"
        })
        assert resp.status_code == 400
        assert "invalid status transition" in resp.json()["detail"].lower()

    def test_status_transition_open_to_resolved_rejected(self, client):
        """OPEN → RESOLVED should be rejected (must go through IN_PROGRESS first)."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={
            "new_status": "RESOLVED"
        })
        assert resp.status_code == 400

    def test_invalid_status_value(self, client):
        """An unrecognised status string should return HTTP 422."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={
            "new_status": "PENDING"
        })
        assert resp.status_code == 422


# ─── 7. Resolve Incident ────────────────────────────────────────────────────────

class TestResolveIncident:
    def test_resolve_incident_success(self, client):
        """Resolving an IN_PROGRESS incident should set status and resolved_at."""
        incident = create_incident(client)
        # Move to IN_PROGRESS first
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "IN_PROGRESS"})
        # Resolve
        resp = client.post(f"/api/incidents/{incident['id']}/resolve")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "RESOLVED"
        assert data["resolved_at"] is not None

    def test_resolve_open_incident_fails(self, client):
        """Resolving an OPEN incident directly should be rejected."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/resolve")
        assert resp.status_code == 400

    def test_resolve_nonexistent_incident(self, client):
        """Resolving a non-existent incident should return HTTP 404."""
        resp = client.post("/api/incidents/99999/resolve")
        assert resp.status_code == 404


# ─── 8. Add Comment ─────────────────────────────────────────────────────────────

class TestAddComment:
    def test_add_comment_success(self, client):
        """An engineer should be able to add a comment to an incident."""
        incident = create_incident(client)
        engineer = create_engineer(client)
        resp = client.post(f"/api/incidents/{incident['id']}/comments", json={
            "engineer_id": engineer["id"],
            "comment": "Investigated the root cause. Restarting services now.",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["comment"] == "Investigated the root cause. Restarting services now."
        assert data["engineer_id"] == engineer["id"]

    def test_add_comment_nonexistent_engineer(self, client):
        """Comment from a non-existent engineer should return HTTP 400."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/comments", json={
            "engineer_id": 99999,
            "comment": "This should fail.",
        })
        assert resp.status_code == 400

    def test_get_comments_for_incident(self, client):
        """Should return all comments for an incident."""
        incident = create_incident(client)
        engineer = create_engineer(client)
        client.post(f"/api/incidents/{incident['id']}/comments", json={
            "engineer_id": engineer["id"],
            "comment": "First comment on this incident.",
        })
        client.post(f"/api/incidents/{incident['id']}/comments", json={
            "engineer_id": engineer["id"],
            "comment": "Second comment with additional findings.",
        })
        resp = client.get(f"/api/incidents/{incident['id']}/comments")
        assert resp.status_code == 200
        assert len(resp.json()) == 2


# ─── 9. Invalid Incident ID ─────────────────────────────────────────────────────

class TestInvalidIncidentId:
    def test_get_invalid_id(self, client):
        assert client.get("/api/incidents/99999").status_code == 404

    def test_update_invalid_id(self, client):
        assert client.put("/api/incidents/99999", json={"title": "New title that works"}).status_code == 404

    def test_delete_invalid_id(self, client):
        assert client.delete("/api/incidents/99999").status_code == 404

    def test_assign_invalid_incident(self, client):
        engineer = create_engineer(client)
        assert client.post("/api/incidents/99999/assign", json={"engineer_id": engineer["id"]}).status_code == 404


# ─── 10. Invalid Engineer ID ────────────────────────────────────────────────────

class TestInvalidEngineerId:
    def test_get_invalid_engineer(self, client):
        assert client.get("/api/engineers/99999").status_code == 404

    def test_assign_invalid_engineer_id(self, client):
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/assign", json={"engineer_id": 99999})
        assert resp.status_code == 400


# ─── 11. Invalid Status Transition ─────────────────────────────────────────────

class TestInvalidStatusTransition:
    def test_closed_to_open_rejected(self, client):
        """A CLOSED incident cannot be reopened."""
        incident = create_incident(client)
        # Walk through full lifecycle
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "IN_PROGRESS"})
        client.post(f"/api/incidents/{incident['id']}/resolve")
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "CLOSED"})
        # Try to reopen a CLOSED incident
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "OPEN"})
        assert resp.status_code == 400

    def test_in_progress_to_closed_rejected(self, client):
        """IN_PROGRESS → CLOSED should be rejected (must be RESOLVED first)."""
        incident = create_incident(client)
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "IN_PROGRESS"})
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "CLOSED"})
        assert resp.status_code == 400

    def test_resolved_to_open_allowed(self, client):
        """RESOLVED → OPEN is a permitted transition (re-open if problem recurs)."""
        incident = create_incident(client)
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "IN_PROGRESS"})
        client.post(f"/api/incidents/{incident['id']}/resolve")
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "OPEN"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "OPEN"
        assert resp.json()["resolved_at"] is None

    def test_status_change_to_resolved_sets_resolved_at(self, client):
        """Transitioning IN_PROGRESS → RESOLVED via /status should record resolved_at."""
        incident = create_incident(client)
        client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "IN_PROGRESS"})
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "RESOLVED"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "RESOLVED"
        assert data["resolved_at"] is not None

    def test_invalid_status_transition_clean_enum_names(self, client):
        """Error details should display clean status names without Enum class prefixes."""
        incident = create_incident(client)
        resp = client.post(f"/api/incidents/{incident['id']}/status", json={"new_status": "CLOSED"})
        assert resp.status_code == 400
        detail = resp.json()["detail"]
        assert "Status." not in detail
        assert "OPEN → CLOSED" in detail
        assert "['IN_PROGRESS']" in detail


class TestValidationAndCodeGeneration:
    def test_whitespace_only_title_rejected(self, client):
        """Whitespace-only title should be rejected with HTTP 422."""
        resp = client.post("/api/incidents", json={
            "title": "     ",
            "description": "Valid description that is long enough for the field.",
            "priority": "LOW",
            "category": "OTHER",
            "reported_by": "user@company.com",
        })
        assert resp.status_code == 422

    def test_whitespace_only_comment_rejected(self, client):
        """Whitespace-only comment should be rejected with HTTP 422."""
        incident = create_incident(client)
        engineer = create_engineer(client)
        resp = client.post(f"/api/incidents/{incident['id']}/comments", json={
            "engineer_id": engineer["id"],
            "comment": "   ",
        })
        assert resp.status_code == 422

    def test_incident_code_avoids_collision_with_existing_codes(self, client, db_session):
        """Generated incident_code should advance past existing INC-XXXX codes."""
        from app.models import Incident

        db_session.add(Incident(
            incident_code="INC-0005",
            title="Seeded incident with higher code",
            description="Existing incident with code INC-0005 at lower primary key.",
            priority="MEDIUM",
            category="OTHER",
            status="OPEN",
            reported_by="ops@company.com",
            sla_deadline=datetime.now(timezone.utc) + timedelta(hours=24),
        ))
        db_session.commit()

        resp = client.post("/api/incidents", json={
            "title": "New incident created after INC-0005",
            "description": "Should receive INC-0006 rather than colliding with existing codes.",
            "priority": "HIGH",
            "category": "APPLICATION",
            "reported_by": "ops@company.com",
        })
        assert resp.status_code == 201
        assert resp.json()["incident_code"] == "INC-0006"
