"""Milestone 4, Day 3: security testing.

Covers login and token security, SQL injection, XSS and input validation, and role-based access.
Test rows use the title prefix SECTEST and are removed afterwards.
"""
import base64
import json
import time
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
import pytest

import app as a
import config
import db

PASSWORD = "Bug@12345"
ACCOUNTS = {
    "admin": "rajesh.kumar@bugflow.com",
    "pm": "priya.sharma@bugflow.com",
    "dev": "vikram.singh@bugflow.com",
    "tester": "swathi.krishnan@bugflow.com",
}


def login(email, password=PASSWORD):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


def token_for(email):
    row = db.query("SELECT user_id, name, email, role FROM users WHERE email = %s", (email,), one=True)
    return pyjwt.encode({"sub": str(row["user_id"]), "role": row["role"], "permissions": [],
                         "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                        config.JWT_SECRET, algorithm="HS256")


@pytest.fixture(autouse=True)
def cleanup():
    yield
    db.execute("DELETE FROM issues WHERE title LIKE %s", ("SECTEST%",))


# ---- Login and passwords -------------------------------------------------------

def test_wrong_password_is_rejected():
    res = a.app.test_client().post("/login", data={"email": ACCOUNTS["dev"], "password": "wrong"})
    assert res.status_code == 302 and "jwt_token" not in " ".join(res.headers.getlist("Set-Cookie"))


def test_unknown_email_and_wrong_password_give_the_same_message():
    client = a.app.test_client()
    client.post("/login", data={"email": "nobody@bugflow.com", "password": "x"})
    unknown = client.get("/login").get_data(as_text=True)
    client2 = a.app.test_client()
    client2.post("/login", data={"email": ACCOUNTS["dev"], "password": "x"})
    wrong = client2.get("/login").get_data(as_text=True)
    assert "Invalid email or password" in unknown and "Invalid email or password" in wrong


def test_passwords_are_stored_as_hashes_not_plain_text():
    rows = db.query("SELECT password FROM users")
    assert rows
    for r in rows:
        assert r["password"].startswith(("scrypt:", "pbkdf2:")), "password is not hashed"
        assert PASSWORD not in r["password"]


def test_jwt_secret_is_not_the_default_placeholder():
    assert config.JWT_SECRET not in ("change-me", "", None)
    assert len(config.JWT_SECRET) >= 32, "JWT secret is too short"


def test_login_cookie_is_http_only():
    res = a.app.test_client().post("/login", data={"email": ACCOUNTS["dev"], "password": PASSWORD})
    cookies = [c for c in res.headers.getlist("Set-Cookie") if c.startswith("jwt_token=")]
    assert cookies and "HttpOnly" in cookies[0], "login cookie can be read by JavaScript"


def test_logout_clears_access():
    client = login(ACCOUNTS["admin"])
    assert client.get("/dashboard").status_code == 200
    client.get("/logout")
    assert client.get("/issues").status_code == 302


# ---- JWT validation ------------------------------------------------------------

def test_no_token_is_redirected_to_login():
    res = a.app.test_client().get("/issues")
    assert res.status_code == 302 and res.headers["Location"].endswith("/login")


def test_token_signed_with_another_secret_is_rejected():
    forged = pyjwt.encode({"sub": "1", "role": "ADMIN", "permissions": [],
                           "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                          "attacker-secret", algorithm="HS256")
    client = a.app.test_client()
    client.set_cookie("jwt_token", forged)
    assert client.get("/issues").status_code == 302


def test_token_with_changed_role_is_rejected():
    """Take a developer's token and change the role inside it to ADMIN, keeping the old signature."""
    parts = token_for(ACCOUNTS["dev"]).split(".")
    payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=="))
    payload["role"] = "ADMIN"
    tampered_payload = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    client = a.app.test_client()
    client.set_cookie("jwt_token", f"{parts[0]}.{tampered_payload}.{parts[2]}")
    assert client.get("/users").status_code == 302


def test_expired_token_is_rejected():
    expired = pyjwt.encode({"sub": "1", "role": "ADMIN", "permissions": [],
                            "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
                           config.JWT_SECRET, algorithm="HS256")
    client = a.app.test_client()
    client.set_cookie("jwt_token", expired)
    assert client.get("/issues").status_code == 302


def test_token_with_no_signature_algorithm_is_rejected():
    unsigned = pyjwt.encode({"sub": "1", "role": "ADMIN", "permissions": [],
                             "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, None, algorithm="none")
    client = a.app.test_client()
    client.set_cookie("jwt_token", unsigned)
    assert client.get("/users").status_code == 302


# ---- SQL injection -------------------------------------------------------------

@pytest.mark.parametrize("payload", ["' OR '1'='1", "admin' --", "'; DROP TABLE issues; --"])
def test_login_is_not_vulnerable_to_sql_injection(payload):
    res = a.app.test_client().post("/login", data={"email": payload, "password": payload})
    assert res.status_code == 302 and "jwt_token" not in " ".join(res.headers.getlist("Set-Cookie"))
    assert db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"] > 0


@pytest.mark.parametrize("term", ["' OR '1'='1", "'; DROP TABLE issues; --", "%' UNION SELECT 1 --"])
def test_issue_search_is_not_vulnerable_to_sql_injection(term):
    client = login(ACCOUNTS["pm"])
    assert client.get("/issues", query_string={"search": term}).status_code == 200
    assert db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"] > 0


def test_project_id_in_url_is_not_vulnerable():
    client = login(ACCOUNTS["pm"])
    res = client.get("/api/projects/PRJ-001' OR '1'='1/issues")
    assert res.status_code == 404


# ---- XSS and input validation --------------------------------------------------

def test_script_in_issue_title_is_escaped_on_the_list_and_detail_pages():
    tester = login(ACCOUNTS["tester"])
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    tester.post("/issues/create", data={
        "title": "SECTEST <script>alert('x')</script>", "description": "d", "issue_type": "Feature Request",
        "severity": "Low", "priority": "P4", "project_id": project, "business_impact": "x"})
    issue = db.query("SELECT issue_id FROM issues WHERE title LIKE %s", ("SECTEST%",), one=True)
    listing = tester.get("/issues", query_string={"search": "SECTEST"}).get_data(as_text=True)
    detail = tester.get(f"/issues/{issue['issue_id']}").get_data(as_text=True)
    for page in (listing, detail):
        assert "<script>alert('x')</script>" not in page
        assert "&lt;script&gt;" in page


def test_script_in_comment_is_escaped():
    tester = login(ACCOUNTS["tester"])
    issue_id = db.query("SELECT issue_id FROM issues ORDER BY issue_id LIMIT 1", one=True)["issue_id"]
    tester.post(f"/issues/{issue_id}/comments", data={"body": '<img src=x onerror="alert(1)">'})
    page = tester.get(f"/issues/{issue_id}").get_data(as_text=True)
    assert '<img src=x onerror="alert(1)">' not in page
    assert "&lt;img" in page


def test_overlong_title_is_rejected_by_the_api():
    tester = login(ACCOUNTS["tester"])
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    res = tester.post("/api/issues", json={"title": "SECTEST " + "x" * 500, "description": "d",
                                           "issue_type": "Feature Request", "business_impact": "x",
                                           "project_id": project})
    assert res.status_code == 400
    stored = db.query("SELECT title FROM issues WHERE title LIKE %s", ("SECTEST xxx%",), one=True)
    assert stored is None or len(stored["title"]) <= 200


@pytest.mark.parametrize("body", [
    {"title": "SECTEST bad type", "description": "d", "issue_type": "Hacked", "project_id": "PRJ-001"},
    {"title": "SECTEST bad priority", "description": "d", "issue_type": "Bug", "priority": "P9",
     "project_id": "PRJ-001"},
    {"title": "SECTEST bad severity", "description": "d", "issue_type": "Bug", "severity": "Apocalyptic",
     "project_id": "PRJ-001"},
])
def test_invalid_values_are_rejected(body):
    res = login(ACCOUNTS["tester"]).post("/api/issues", json=body)
    assert res.status_code == 400


def test_malformed_json_body_is_rejected():
    res = login(ACCOUNTS["tester"]).post("/api/issues", data="{not json", content_type="application/json")
    assert res.status_code == 400


# ---- Role-based access control ---------------------------------------------------

PAGE_ACCESS = [
    # (page, admin, pm, developer, tester) - True = allowed, False = sent back to the dashboard (302)
    ("/users", True, False, False, False),
    ("/settings", True, False, False, False),
    ("/database", True, False, False, False),
    ("/reports", True, True, False, False),
    ("/backlog", True, True, False, False),
    ("/sprints", True, True, True, True),
]


@pytest.mark.parametrize("path, admin, pm, dev, tester", PAGE_ACCESS)
def test_page_access_matches_the_role_matrix(path, admin, pm, dev, tester):
    expected = {"admin": admin, "pm": pm, "dev": dev, "tester": tester}
    for role, allowed in expected.items():
        res = login(ACCOUNTS[role]).get(path)
        if allowed:
            assert res.status_code == 200, f"{role} should reach {path}"
        else:
            assert res.status_code == 302, f"{role} should not reach {path}"


API_ACCESS = [
    ("GET", "/api/analytics/summary", ["admin", "pm"]),
    ("GET", "/api/reports/summary", ["admin", "pm"]),
    ("GET", "/api/analytics/trend", ["admin", "pm"]),
]


@pytest.mark.parametrize("method, path, allowed_roles", API_ACCESS)
def test_api_access_matches_the_role_matrix(method, path, allowed_roles):
    for role in ["admin", "pm", "dev", "tester"]:
        res = login(ACCOUNTS[role]).get(path)
        if role in allowed_roles:
            assert res.status_code == 200, f"{role} should reach {path}"
        else:
            assert res.status_code == 403, f"{role} should be refused {path}"


def test_developer_cannot_assign_issues_or_read_other_developers_issues():
    pm, dev = login(ACCOUNTS["pm"]), login(ACCOUNTS["dev"])
    other = db.query("SELECT issue_id FROM issues WHERE assigned_to IS DISTINCT FROM "
                     "(SELECT user_id FROM users WHERE email = %s) LIMIT 1",
                     (ACCOUNTS["dev"],), one=True)
    assert dev.post(f"/api/issues/{other['issue_id']}/assign", json={"assigned_to": None}).status_code == 403
    assert dev.get(f"/api/issues/{other['issue_id']}").status_code == 403
    assert dev.post(f"/api/issues/{other['issue_id']}/status", json={"status": "In Progress"}).status_code == 403


def test_tester_cannot_delete_issues_but_manager_can():
    tester = login(ACCOUNTS["tester"])
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    tester.post("/api/issues", json={"title": "SECTEST delete me", "description": "d",
                                     "issue_type": "Feature Request", "business_impact": "x",
                                     "project_id": project})
    issue = db.query("SELECT issue_id FROM issues WHERE title = 'SECTEST delete me'", one=True)
    assert tester.delete(f"/api/issues/{issue['issue_id']}").status_code == 403
    assert login(ACCOUNTS["pm"]).delete(f"/api/issues/{issue['issue_id']}").status_code == 200
