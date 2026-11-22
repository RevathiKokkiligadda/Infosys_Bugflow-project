"""Milestone 3, Day 2: project-wise issues API, reporting API, status codes and error messages.

Runs against the real BugFlow database. Issues created by a test are deleted at the end.
"""
import pytest

import app as a
import db

PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
TESTER = "swathi.krishnan@bugflow.com"
PASSWORD = "Bug@12345"
PROJECT = "PRJ-001"


def api_login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    res = client.post("/api/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200
    return client


@pytest.fixture(autouse=True)
def cleanup():
    yield
    db.execute("DELETE FROM issues WHERE title LIKE %s", ("DAY2API%",))


def db_count(sql, params=()):
    return db.query(sql, params, one=True)["n"]


# ---- Project-wise issues ------------------------------------------------------

def test_project_issues_returns_every_issue_of_the_project():
    res = api_login(PM).get(f"/api/projects/{PROJECT}/issues")
    body = res.get_json()
    assert res.status_code == 200
    assert body["project_id"] == PROJECT
    assert body["count"] == db_count("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s", (PROJECT,))
    assert len(body["issues"]) == body["count"]


def test_developer_sees_only_assigned_issues_in_a_project():
    dev_id = db.query("SELECT user_id FROM users WHERE email = %s", (DEV,), one=True)["user_id"]
    res = api_login(DEV).get(f"/api/projects/{PROJECT}/issues")
    expected = db_count("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s AND assigned_to = %s",
                        (PROJECT, dev_id))
    assert res.status_code == 200
    assert res.get_json()["count"] == expected


def test_unknown_project_returns_404_json():
    res = api_login(PM).get("/api/projects/PRJ-NOPE/issues")
    assert res.status_code == 404
    assert res.get_json()["error"] == "Project not found"


def test_project_issues_requires_login():
    res = a.app.test_client().get(f"/api/projects/{PROJECT}/issues")
    assert res.status_code == 401
    assert "error" in res.get_json()


# ---- Reporting API --------------------------------------------------------------

def test_report_totals_match_the_database():
    body = api_login(PM).get("/api/reports/summary").get_json()
    assert body["total"] == db_count("SELECT COUNT(*) AS n FROM issues")
    assert sum(body["by_status"].values()) == body["total"]
    assert body["completed"] + body["pending"] == body["total"]


def test_report_can_be_limited_to_one_project():
    body = api_login(PM).get(f"/api/reports/summary?project_id={PROJECT}").get_json()
    assert body["project_id"] == PROJECT
    assert body["total"] == db_count("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s", (PROJECT,))


def test_developer_cannot_view_the_report():
    res = api_login(DEV).get("/api/reports/summary")
    assert res.status_code == 403
    assert "error" in res.get_json()


# ---- Status codes and error messages ----------------------------------------

def test_create_returns_201_and_missing_title_returns_400():
    tester = api_login(TESTER)
    ok = tester.post("/api/issues", json={"title": "DAY2API created", "description": "d",
                                          "issue_type": "Feature Request", "business_impact": "saves time",
                                          "project_id": PROJECT})
    assert ok.status_code == 201
    bad = tester.post("/api/issues", json={"description": "d"})
    assert bad.status_code == 400
    assert "error" in bad.get_json()


def test_bug_without_steps_lists_the_missing_fields():
    res = api_login(TESTER).post("/api/issues", json={"title": "DAY2API bug", "description": "d",
                                                      "issue_type": "Bug", "project_id": PROJECT})
    assert res.status_code == 400
    assert "Steps to Reproduce" in res.get_json()["fields"]


def test_unknown_issue_returns_404():
    assert api_login(PM).get("/api/issues/BUG-999999").status_code == 404


def test_unknown_endpoint_returns_json_404():
    res = api_login(PM).get("/api/does-not-exist")
    assert res.status_code == 404
    assert res.get_json()["error"] == "Endpoint not found"


def test_wrong_method_returns_json_405():
    res = api_login(PM).delete("/api/reports/summary")
    assert res.status_code == 405
    assert "not allowed" in res.get_json()["error"]


def test_assignment_to_a_non_developer_is_rejected():
    pm = api_login(PM)
    issue = pm.post("/api/issues", json={"title": "DAY2API assign", "description": "d",
                                         "issue_type": "Feature Request", "business_impact": "x",
                                         "project_id": PROJECT}).get_json()
    pm_id = db.query("SELECT user_id FROM users WHERE email = %s", (PM,), one=True)["user_id"]
    res = pm.post(f"/api/issues/{issue['issue_id']}/assign", json={"assigned_to": pm_id})
    assert res.status_code == 400
    assert "DEVELOPER" in res.get_json()["error"]


def test_status_update_rules_return_200_400_and_409_style_errors():
    pm = api_login(PM)
    issue = pm.post("/api/issues", json={"title": "DAY2API status", "description": "d",
                                         "issue_type": "Feature Request", "business_impact": "x",
                                         "project_id": PROJECT}).get_json()
    url = f"/api/issues/{issue['issue_id']}/status"
    assert pm.post(url, json={"status": "In Progress"}).status_code == 200
    assert pm.post(url, json={"status": "Closed"}).status_code == 400
    assert pm.post(url, json={}).status_code == 400
