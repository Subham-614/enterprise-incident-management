"""
Tests for the dashboard API and SLA breach detection.
"""

from datetime import datetime, timedelta, timezone


# ─── Helpers ─────────────────────────────────────────────────────────────────────

def create_incident(client, overrides=None):
    payload = {
        "title": "Default test incident title here",
        "description": "Detailed description of the incident for testing purposes.",
        "priority": "MEDIUM",
        "category": "APPLICATION",
        "reported_by": "tester@company.com",
    }
    if overrides:
        payload.update(overrides)
    resp = client.post("/api/incidents", json=payload)
    assert resp.status_code == 201
    return resp.json()


def create_engineer(client):
    resp = client.post("/api/engineers", json={
        "name": "Test Engineer",
        "email": "engineer@company.com",
        "team": "Support",
    })
    assert resp.status_code == 201
    return resp.json()


# ─── Dashboard Tests ─────────────────────────────────────────────────────────────

class TestDashboard:
    def test_dashboard_empty(self, client):
        """Dashboard with no incidents should return all zeros."""
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_incidents"] == 0
        assert data["open_incidents"] == 0
        assert data["in_progress_incidents"] == 0
        assert data["resolved_incidents"] == 0
        assert data["closed_incidents"] == 0
        assert data["critical_incidents"] == 0
        assert data["high_priority_incidents"] == 0
        assert data["sla_breached_incidents"] == 0

    def test_dashboard_counts_incidents(self, client):
        """Dashboard should reflect the correct counts after creating incidents."""
        create_incident(client, overrides={"priority": "CRITICAL"})
        create_incident(client, overrides={"priority": "HIGH"})
        create_incident(client, overrides={"priority": "MEDIUM"})

        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_incidents"] == 3
        assert data["open_incidents"] == 3
        assert data["critical_incidents"] == 1
        assert data["high_priority_incidents"] == 1

    def test_dashboard_in_progress_count(self, client):
        """Dashboard should reflect IN_PROGRESS incident count correctly."""
        inc = create_incident(client)
        client.post(f"/api/incidents/{inc['id']}/status", json={"new_status": "IN_PROGRESS"})

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["open_incidents"] == 0
        assert data["in_progress_incidents"] == 1

    def test_dashboard_resolved_and_closed_counts(self, client):
        """Dashboard should count RESOLVED and CLOSED incidents separately."""
        # Incident 1: RESOLVED
        inc1 = create_incident(client)
        client.post(f"/api/incidents/{inc1['id']}/status", json={"new_status": "IN_PROGRESS"})
        client.post(f"/api/incidents/{inc1['id']}/resolve")

        # Incident 2: CLOSED
        inc2 = create_incident(client, overrides={"title": "Second incident for closure test"})
        client.post(f"/api/incidents/{inc2['id']}/status", json={"new_status": "IN_PROGRESS"})
        client.post(f"/api/incidents/{inc2['id']}/resolve")
        client.post(f"/api/incidents/{inc2['id']}/status", json={"new_status": "CLOSED"})

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["resolved_incidents"] == 1
        assert data["closed_incidents"] == 1
        assert data["total_incidents"] == 2

    def test_dashboard_response_has_all_fields(self, client):
        """Dashboard response must contain all required fields."""
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        required_fields = [
            "total_incidents", "open_incidents", "in_progress_incidents",
            "resolved_incidents", "closed_incidents", "critical_incidents",
            "high_priority_incidents", "sla_breached_incidents",
        ]
        for field in required_fields:
            assert field in data, f"Missing field: {field}"


# ─── SLA Breach Detection Tests ──────────────────────────────────────────────────

class TestSLABreach:
    def test_sla_breached_endpoint_returns_list(self, client):
        """SLA breached endpoint should return a list (empty if none breached)."""
        resp = client.get("/api/incidents/sla-breached")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_new_incident_not_breached(self, client):
        """A freshly created incident should not appear in SLA breached list."""
        create_incident(client)
        resp = client.get("/api/incidents/sla-breached")
        assert resp.status_code == 200
        # Fresh incident has SLA deadline in the future
        assert len(resp.json()) == 0

    def test_resolved_incident_not_in_sla_breached(self, client):
        """A resolved incident should not appear in the SLA breached list even if past deadline."""
        inc = create_incident(client)
        client.post(f"/api/incidents/{inc['id']}/status", json={"new_status": "IN_PROGRESS"})
        client.post(f"/api/incidents/{inc['id']}/resolve")

        resp = client.get("/api/incidents/sla-breached")
        breached = resp.json()
        # Resolved incidents are excluded from SLA breach list
        ids = [i["incident_code"] for i in breached]
        assert inc["incident_code"] not in ids

    def test_sla_breached_fields_present(self, client, db_session):
        """
        Manually insert an incident with a past SLA deadline to test breach detection.
        Validates that the response contains all required SLA breach fields.
        """
        from app.models import Incident

        past_deadline = datetime.now(timezone.utc) - timedelta(hours=5)
        breached_incident = Incident(
            incident_code="INC-TEST1",
            title="Past SLA deadline incident in open state",
            description="This incident was created with a past SLA deadline for testing.",
            priority="CRITICAL",
            category="APPLICATION",
            status="OPEN",
            reported_by="sla-tester@company.com",
            sla_deadline=past_deadline,
        )
        db_session.add(breached_incident)
        db_session.commit()

        resp = client.get("/api/incidents/sla-breached")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

        entry = next((i for i in data if i["incident_code"] == "INC-TEST1"), None)
        assert entry is not None
        # Verify all required fields are present
        for field in ["incident_code", "title", "priority", "status", "sla_deadline"]:
            assert field in entry, f"Missing field in SLA breached response: {field}"

    def test_dashboard_sla_breached_count(self, client, db_session):
        """Dashboard sla_breached_incidents count should reflect actual breaches."""
        from app.models import Incident

        past_deadline = datetime.now(timezone.utc) - timedelta(hours=10)
        db_session.add(Incident(
            incident_code="INC-BREACH1",
            title="First SLA breached incident for dashboard count",
            description="This incident has an SLA deadline in the past for testing.",
            priority="HIGH",
            category="NETWORK",
            status="OPEN",
            reported_by="monitor@company.com",
            sla_deadline=past_deadline,
        ))
        db_session.add(Incident(
            incident_code="INC-BREACH2",
            title="Second SLA breached incident for dashboard count",
            description="This incident also has an SLA deadline in the past for testing.",
            priority="CRITICAL",
            category="PAYMENT",
            status="IN_PROGRESS",
            reported_by="monitor@company.com",
            sla_deadline=past_deadline,
        ))
        db_session.commit()

        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        assert resp.json()["sla_breached_incidents"] == 2
