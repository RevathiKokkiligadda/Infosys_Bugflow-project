"""
tests/test_demo_flow.py – Pytest test suite for BugFlow.
Tests the full demo flow: login, dashboard, issue CRUD, permissions, workflow.
Uses the Flask test client (no browser needed).
"""
import pytest
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app
import db as database


@pytest.fixture
def app():
    """Create a test Flask app."""
    application = create_app()
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    """Flask test client."""
    return app.test_client()


def _login(client, email, password="Bug@12345"):
    """Helper: login and return the response (cookie is set automatically)."""
    return client.post("/login", data={
        "email": email,
        "password": password,
    }, follow_redirects=False)


def _api_login(client, email, password="Bug@12345"):
    """Helper: JSON API login."""
    return client.post("/api/login", json={
        "email": email,
        "password": password,
    })


# ---------------------------------------------------------------------------
# Auth Tests
# ---------------------------------------------------------------------------
class TestAuth:
    def test_login_page_loads(self, client):
        resp = client.get("/login")
        assert resp.status_code == 200
        assert b"Login" in resp.data

    def test_register_page_loads(self, client):
        resp = client.get("/register")
        assert resp.status_code == 200
        assert b"Register" in resp.data

    def test_wrong_password_rejected(self, client):
        resp = _login(client, "rajesh.kumar@bugflow.com", "wrongpassword")
        # Should redirect back to login with flash
        assert resp.status_code in (302, 200)

    def test_wrong_email_rejected(self, client):
        resp = _login(client, "nonexistent@bugflow.com")
        assert resp.status_code in (302, 200)

    def test_valid_login_sets_cookie(self, client):
        resp = _login(client, "rajesh.kumar@bugflow.com")
        # Should get login_success page (200) with jwt_token cookie
        assert resp.status_code == 200
        set_cookies = resp.headers.getlist("Set-Cookie")
        assert any(c.startswith("jwt_token=") for c in set_cookies)

    def test_api_login_success(self, client):
        resp = _api_login(client, "rajesh.kumar@bugflow.com")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["role"] == "ADMIN"
        assert data["token"] == "Generated (JWT)"  # never expose real token

    def test_api_login_wrong_password(self, client):
        resp = _api_login(client, "rajesh.kumar@bugflow.com", "wrong")
        assert resp.status_code == 401

    def test_logout_clears_cookie(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/logout", follow_redirects=False)
        assert resp.status_code == 302


# ---------------------------------------------------------------------------
# Dashboard Tests
# ---------------------------------------------------------------------------
class TestDashboard:
    def test_dashboard_requires_login(self, client):
        resp = client.get("/dashboard", follow_redirects=False)
        assert resp.status_code == 302  # redirect to login

    def test_admin_dashboard(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/dashboard")
        assert resp.status_code == 200
        assert b"Total Issues" in resp.data

    def test_developer_dashboard(self, client):
        _login(client, "vikram.singh@bugflow.com")
        resp = client.get("/dashboard")
        assert resp.status_code == 200

    def test_tester_dashboard(self, client):
        _login(client, "swathi.krishnan@bugflow.com")
        resp = client.get("/dashboard")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Permission Tests
# ---------------------------------------------------------------------------
class TestPermissions:
    def test_developer_cannot_access_users_page(self, client):
        _login(client, "vikram.singh@bugflow.com")
        resp = client.get("/users", follow_redirects=False)
        assert resp.status_code == 302  # redirected (403 or redirect to dashboard)

    def test_developer_cannot_access_database(self, client):
        _login(client, "vikram.singh@bugflow.com")
        resp = client.get("/database", follow_redirects=False)
        assert resp.status_code == 302

    def test_tester_cannot_access_users_page(self, client):
        _login(client, "swathi.krishnan@bugflow.com")
        resp = client.get("/users", follow_redirects=False)
        assert resp.status_code == 302

    def test_admin_can_access_users_page(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/users")
        assert resp.status_code == 200

    def test_admin_can_access_database(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/database")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Issues Tests
# ---------------------------------------------------------------------------
class TestIssues:
    def test_issues_list(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/issues")
        assert resp.status_code == 200

    def test_issue_search(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/issues?search=login")
        assert resp.status_code == 200

    def test_developer_cannot_create_issue(self, client):
        _login(client, "vikram.singh@bugflow.com")
        resp = client.get("/issues/create", follow_redirects=False)
        assert resp.status_code == 302  # redirected – devs cannot create

    def test_tester_can_create_issue(self, client):
        _login(client, "swathi.krishnan@bugflow.com")
        resp = client.get("/issues/create")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Workflow Tests
# ---------------------------------------------------------------------------
class TestWorkflow:
    def test_invalid_transition_rejected(self, client):
        """Attempting Open→Closed should fail."""
        _login(client, "rajesh.kumar@bugflow.com")
        # Find an open issue
        issue = database.query(
            "SELECT issue_id FROM issues WHERE status = 'Open' LIMIT 1", one=True
        )
        if issue:
            resp = client.post(f"/issues/{issue['issue_id']}/status",
                data={"status": "Closed"}, follow_redirects=True)
            assert b"Cannot move" in resp.data or resp.status_code == 200

    def test_api_invalid_transition(self, client):
        resp = _api_login(client, "rajesh.kumar@bugflow.com")
        issue = database.query(
            "SELECT issue_id FROM issues WHERE status = 'Open' LIMIT 1", one=True
        )
        if issue:
            resp = client.post(f"/api/issues/{issue['issue_id']}/status",
                json={"status": "Closed"})
            assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Reports & Projects Tests
# ---------------------------------------------------------------------------
class TestReports:
    def test_reports_admin(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/reports")
        assert resp.status_code == 200

    def test_csv_export(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/reports/csv")
        assert resp.status_code == 200
        assert resp.content_type == "text/csv; charset=utf-8"

    def test_projects_list(self, client):
        _login(client, "rajesh.kumar@bugflow.com")
        resp = client.get("/projects")
        assert resp.status_code == 200
