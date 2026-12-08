"""Milestone 4, Day 1: integration test. One issue travels through every module.

Steps run in order. Each step uses the real web pages or API and checks what was stored in PostgreSQL.
"""
import hashlib
import hmac
import io
import json
import os

import app as a
import db

SECRET = "integration-secret"
os.environ["GITHUB_WEBHOOK_SECRET"] = SECRET
PASSWORD = "Bug@12345"
USERS = {
    "admin": "rajesh.kumar@bugflow.com",
    "pm": "priya.sharma@bugflow.com",
    "dev": "vikram.singh@bugflow.com",
    "tester": "swathi.krishnan@bugflow.com",
}
STATE = {}


def login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def user_id(email):
    return db.query("SELECT user_id FROM users WHERE email = %s", (email,), one=True)["user_id"]


def row(issue_id):
    return db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)


def test_step1_tester_reports_a_bug_on_the_web_form():
    tester = login(USERS["tester"])
    project = db.query("SELECT project_id FROM projects ORDER BY project_id LIMIT 1", one=True)["project_id"]
    res = tester.post("/issues/create", data={
        "title": "INTEGRATION login fails", "description": "Login returns 500",
        "issue_type": "Bug", "severity": "High", "priority": "P1", "project_id": project,
        "affected_module": "Login", "assigned_to": "",
        "steps_to_reproduce": "1. Open login 2. Submit", "expected_result": "Dashboard",
        "actual_result": "HTTP 500",
    })
    assert res.status_code == 302
    created = db.query("SELECT * FROM issues WHERE title = 'INTEGRATION login fails'", one=True)
    assert created["status"] == "Open"
    assert created["reported_by"] == user_id(USERS["tester"])
    STATE["id"] = created["issue_id"]


def test_step2_manager_assigns_and_adds_to_sprint():
    pm = login(USERS["pm"])
    issue_id, dev_id = STATE["id"], user_id(USERS["dev"])
    assert pm.post(f"/api/issues/{issue_id}/assign", json={"assigned_to": dev_id}).status_code == 200
    assert row(issue_id)["assigned_to"] == dev_id

    pm.post("/sprints/create", data={"name": "INTEGRATION sprint",
                                     "start_date": "2026-11-01", "end_date": "2026-11-30"})
    sprint = db.query("SELECT sprint_id FROM sprints WHERE name = 'INTEGRATION sprint'", one=True)
    pm.post("/backlog/assign", data={"sprint_id": sprint["sprint_id"], "issue_ids": [issue_id]})
    assert row(issue_id)["sprint_id"] == sprint["sprint_id"]
    STATE["sprint"] = sprint["sprint_id"]


def test_step3_developer_works_on_the_issue():
    dev = login(USERS["dev"])
    issue_id = STATE["id"]
    assert dev.get(f"/api/issues/{issue_id}").status_code == 200
    assert dev.post(f"/api/issues/{issue_id}/status", json={"status": "In Progress"}).status_code == 200
    assert row(issue_id)["status"] == "In Progress"
    assert dev.post(f"/issues/{issue_id}/comments", data={"body": "Reproduced, fixing now"}).status_code == 302
    res = dev.post(f"/issues/{issue_id}/attachments",
                   data={"file": (io.BytesIO(b"HTTP 500 at login"), "login.log")},
                   content_type="multipart/form-data")
    assert res.status_code == 302
    assert db.query("SELECT COUNT(*) AS n FROM attachments WHERE issue_id = %s", (issue_id,), one=True)["n"] == 1


def test_step4_commit_moves_the_issue_to_testing():
    issue_id = STATE["id"]
    body = json.dumps({"repository": {"full_name": "team/bugflow"}, "commits": [{
        "id": "1ab2c3d4e5" + "0" * 30, "message": f"Fixes {issue_id} login 500",
        "timestamp": "2026-11-22T10:00:00+05:30", "url": "https://github.com/team/bugflow/commit/1ab2c3d4",
        "author": {"name": "Vikram Singh"}}]}).encode()
    signature = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    res = a.app.test_client().post("/github/webhook", data=body, headers={
        "Content-Type": "application/json", "X-GitHub-Event": "push", "X-Hub-Signature-256": signature})
    assert res.get_json()["linked"] == 1
    assert row(issue_id)["status"] == "Testing"


def test_step5_tester_verifies_and_resolves():
    tester = login(USERS["tester"])
    issue_id = STATE["id"]
    assert tester.post(f"/api/issues/{issue_id}/status", json={"status": "Resolved"}).status_code == 200
    stored = row(issue_id)
    assert stored["status"] == "Resolved" and stored["resolution_date"] is not None


def test_step6_manager_closes_and_board_reflects_it():
    pm = login(USERS["pm"])
    issue_id = STATE["id"]
    assert pm.post(f"/api/issues/{issue_id}/status", json={"status": "Closed"}).status_code == 200
    assert row(issue_id)["closed_date"] is not None
    board = pm.get(f"/sprints/{STATE['sprint']}/board").get_data(as_text=True)
    assert issue_id in board[board.index('id="col-done"'):]


def test_step7_history_records_every_step_in_order():
    issue_id = STATE["id"]
    actions = [r["action"] for r in db.query(
        "SELECT action FROM issue_activity WHERE issue_id = %s ORDER BY activity_id", (issue_id,))]
    for expected in ["created", "assigned", "sprint_assigned", "status_changed", "commented",
                     "attachment_added", "commit_linked", "automation"]:
        assert expected in actions, f"{expected} missing from history"
    moves = [(r["old_value"], r["new_value"]) for r in db.query(
        "SELECT old_value, new_value FROM issue_activity WHERE issue_id = %s AND action = 'status_changed' "
        "ORDER BY activity_id", (issue_id,))]
    assert moves == [("Open", "In Progress"), ("In Progress", "Testing"),
                     ("Testing", "Resolved"), ("Resolved", "Closed")]


def test_step8_analytics_dashboard_and_issue_page_include_the_issue():
    issue_id = STATE["id"]
    admin = login(USERS["admin"])
    summary = admin.get("/api/analytics/summary").get_json()
    assert summary["closed"] >= 1
    project_id = row(issue_id)["project_id"]
    assert issue_id in admin.get(f"/api/projects/{project_id}/issues").get_data(as_text=True)
    assert "Issue Status Overview" in admin.get("/dashboard").get_data(as_text=True)
    page = admin.get(f"/issues/{issue_id}").get_data(as_text=True)
    assert "GitHub Commits" in page and "Attachments" in page and "Status Workflow" in page


def test_step9_cleanup_test_data():
    db.execute("DELETE FROM issues WHERE title = 'INTEGRATION login fails'")
    db.execute("DELETE FROM sprints WHERE name = 'INTEGRATION sprint'")
