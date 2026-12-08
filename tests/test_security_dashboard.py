"""Milestone 4, Day 3: the Security Testing Dashboard (Admin only), live checks and security events."""
import re
import uuid

import app as a
import db
import security_log

ADMIN = "rajesh.kumar@bugflow.com"
PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"


def client_for(email, password=PASSWORD):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


def test_admin_sees_the_security_dashboard():
    html = client_for(ADMIN).get("/security").get_data(as_text=True)
    for text in ("Security Testing Dashboard", "Security Score", "Threats Detected",
                 "Auth Failures", "Secure Endpoints", "Security Checks",
                 "Role Access Test", "Access Control Validation", "Recent Security Events"):
        assert text in html, text


def test_dashboard_shows_all_six_checks_passing():
    html = client_for(ADMIN).get("/security").get_data(as_text=True)
    for check in ("Authentication &amp; Authorization", "JWT Token Validation",
                  "SQL Injection Prevention", "XSS Protection", "Input Validation",
                  "Role-Based Access Control"):
        assert check in html or check.replace("&amp;", "&") in html, check
    assert html.count(">Passed<") == 6
    assert "Failed<" not in html


def test_security_score_is_100_percent():
    html = client_for(ADMIN).get("/security").get_data(as_text=True)
    assert re.search(r'id="kpi-score"[^>]*>\s*100%', html)


def test_each_role_passes_its_access_test():
    html = client_for(ADMIN).get("/security").get_data(as_text=True)
    assert re.search(r"const roleValues = \[100, 100, 100, 100\]", html) or html.count("100") >= 4
    assert html.count(">Valid<") == 4


def test_other_roles_cannot_open_the_security_dashboard():
    for email in (PM, DEV):
        res = client_for(email).get("/security")
        assert res.status_code == 302


def test_failed_login_is_recorded_as_an_auth_failure():
    marker = f"nobody-{uuid.uuid4().hex[:8]}@example.com"
    client_for(marker, "wrong-password")
    row = db.query("SELECT * FROM security_events WHERE actor_email = %s ORDER BY event_id DESC",
                   (marker,), one=True)
    assert row is not None
    assert row["event_type"] == "login_attempt" and row["status"] == "Blocked"
    assert row["ip_address"] is not None


def test_successful_login_is_recorded():
    client_for(DEV)
    row = db.query("SELECT * FROM security_events WHERE actor_email = %s AND status = 'Allowed' "
                   "ORDER BY event_id DESC", (DEV,), one=True)
    assert row is not None and row["event_type"] == "login_attempt"


def test_denied_page_is_recorded_as_a_blocked_role_access():
    client = client_for(DEV)
    client.get("/users")
    row = db.query("SELECT * FROM security_events WHERE event_type = 'role_access' AND actor_email = %s "
                   "ORDER BY event_id DESC", (DEV,), one=True)
    assert row is not None and row["status"] == "Blocked"
    assert "/users" in row["details"]


def test_security_checks_do_not_create_threat_events():
    before = db.query("SELECT COUNT(*) AS n FROM security_events WHERE status = 'Blocked'", one=True)["n"]
    client_for(ADMIN).get("/security")
    after = db.query("SELECT COUNT(*) AS n FROM security_events WHERE status = 'Blocked'", one=True)["n"]
    assert before == after


def test_counts_and_events_are_shown_on_the_page():
    marker = f"nobody-{uuid.uuid4().hex[:8]}@example.com"
    client_for(marker, "wrong")
    html = client_for(ADMIN).get("/security").get_data(as_text=True)
    assert marker in html
    counts = security_log.counts()
    assert counts["auth_failures"] >= 1
    assert re.search(rf'id="kpi-auth"[^>]*>\s*{counts["auth_failures"]}\s*<', html)
