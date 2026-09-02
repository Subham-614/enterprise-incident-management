"""
Tests for engineer API endpoints.
"""


# ─── Helpers ─────────────────────────────────────────────────────────────────────

def create_engineer(client, name="Alice Chen", email="alice@company.com", team="Platform"):
    resp = client.post("/api/engineers", json={"name": name, "email": email, "team": team})
    assert resp.status_code == 201
    return resp.json()


# ─── Tests ───────────────────────────────────────────────────────────────────────

class TestEngineerCreate:
    def test_create_engineer_success(self, client):
        """A valid engineer payload should return 201 with the created engineer."""
        resp = client.post("/api/engineers", json={
            "name": "Bob Martinez",
            "email": "bob.martinez@company.com",
            "team": "DevOps",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Bob Martinez"
        assert data["email"] == "bob.martinez@company.com"
        assert data["team"] == "DevOps"
        assert "id" in data

    def test_create_engineer_duplicate_email(self, client):
        """Creating two engineers with the same email should return HTTP 400."""
        create_engineer(client)
        resp = client.post("/api/engineers", json={
            "name": "Duplicate Engineer",
            "email": "alice@company.com",
            "team": "Other Team",
        })
        assert resp.status_code == 400
        assert "already exists" in resp.json()["detail"].lower()

    def test_create_engineer_invalid_email(self, client):
        """An invalid email address should return HTTP 422."""
        resp = client.post("/api/engineers", json={
            "name": "Test User",
            "email": "not-an-email",
            "team": "QA",
        })
        assert resp.status_code == 422

    def test_create_engineer_name_too_short(self, client):
        """Name shorter than 2 characters should return HTTP 422."""
        resp = client.post("/api/engineers", json={
            "name": "A",
            "email": "test@company.com",
            "team": "QA",
        })
        assert resp.status_code == 422


class TestEngineerRetrieve:
    def test_get_engineer_by_id(self, client):
        """Should retrieve a created engineer by ID."""
        engineer = create_engineer(client)
        resp = client.get(f"/api/engineers/{engineer['id']}")
        assert resp.status_code == 200
        assert resp.json()["email"] == engineer["email"]

    def test_get_engineer_not_found(self, client):
        """Non-existent engineer should return HTTP 404."""
        resp = client.get("/api/engineers/99999")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    def test_list_engineers_empty(self, client):
        """Listing engineers with no data should return an empty list."""
        resp = client.get("/api/engineers")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_engineers_returns_all(self, client):
        """All created engineers should appear in the list response."""
        create_engineer(client, name="Alice", email="alice@company.com")
        create_engineer(client, name="Bob", email="bob@company.com")
        create_engineer(client, name="Carol", email="carol@company.com")
        resp = client.get("/api/engineers")
        assert resp.status_code == 200
        assert len(resp.json()) == 3
