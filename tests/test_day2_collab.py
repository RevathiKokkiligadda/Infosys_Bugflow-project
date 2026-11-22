"""Day 2 checks: comments, attachments and activity history.

Runs against the real BugFlow database. Test data uses the issue id DAY2-T1 and is removed afterwards.
"""
import io
import os

import pytest

import app as a
import db

TESTER = "swathi.krishnan@bugflow.com"
PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"
ISSUE = "DAY2-T1"


def login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def user_id(email):
    return db.query("SELECT user_id FROM users WHERE email = %s", (email,), one=True)["user_id"]


def upload_dir():
    return a.app.config["UPLOAD_FOLDER"]


@pytest.fixture(autouse=True)
def issue_and_cleanup():
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))
    db.execute(
        """INSERT INTO issues (issue_id, title, description, issue_type, severity, priority, status,
                               project_id, reported_by, assigned_to, created_date)
           VALUES (%s, 'DAY2TEST issue', 'test issue', 'Bug', 'High', 'P2', 'Open',
                   (SELECT project_id FROM projects ORDER BY project_id LIMIT 1), %s, NULL, CURRENT_DATE)""",
        (ISSUE, user_id(TESTER)),
    )
    yield
    for row in db.query("SELECT stored_name FROM attachments WHERE issue_id = %s", (ISSUE,)):
        path = os.path.join(upload_dir(), row["stored_name"])
        if os.path.exists(path):
            os.remove(path)
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))


def activity(action=None):
    if action:
        return db.query("SELECT * FROM issue_activity WHERE issue_id = %s AND action = %s "
                        "ORDER BY activity_id", (ISSUE, action))
    return db.query("SELECT * FROM issue_activity WHERE issue_id = %s ORDER BY activity_id", (ISSUE,))


# ---- Comments ---------------------------------------------------------------

def test_comment_is_saved_with_author_and_time(client=None):
    tester = login(TESTER)
    tester.post(f"/issues/{ISSUE}/comments", data={"body": "Reproduced on Windows 11"})
    row = db.query("SELECT * FROM comments WHERE issue_id = %s", (ISSUE,), one=True)
    assert row["body"] == "Reproduced on Windows 11"
    assert row["author_id"] == user_id(TESTER)
    assert row["created_at"] is not None
    page = tester.get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "Reproduced on Windows 11" in page
    assert "Swathi Krishnan" in page


def test_empty_comment_is_rejected():
    login(TESTER).post(f"/issues/{ISSUE}/comments", data={"body": "   "})
    assert db.query("SELECT COUNT(*) AS n FROM comments WHERE issue_id = %s", (ISSUE,), one=True)["n"] == 0


def test_several_comments_are_all_kept():
    tester, pm = login(TESTER), login(PM)
    tester.post(f"/issues/{ISSUE}/comments", data={"body": "First comment"})
    pm.post(f"/issues/{ISSUE}/comments", data={"body": "Second comment"})
    tester.post(f"/issues/{ISSUE}/comments", data={"body": "Third comment"})
    bodies = [r["body"] for r in db.query(
        "SELECT body FROM comments WHERE issue_id = %s ORDER BY comment_id", (ISSUE,))]
    assert bodies == ["First comment", "Second comment", "Third comment"]
    page = tester.get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert all(text in page for text in bodies)


# ---- Attachments ------------------------------------------------------------

def test_attachment_uploads_and_downloads():
    tester = login(TESTER)
    res = tester.post(
        f"/issues/{ISSUE}/attachments",
        data={"file": (io.BytesIO(b"ERROR 500 at line 42"), "server.log")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 302
    att = db.query("SELECT * FROM attachments WHERE issue_id = %s", (ISSUE,), one=True)
    assert att["original_name"] == "server.log"
    assert os.path.exists(os.path.join(upload_dir(), att["stored_name"]))
    download = tester.get(f"/attachments/{att['attachment_id']}")
    assert download.status_code == 200
    assert download.data == b"ERROR 500 at line 42"
    assert "attachment" in download.headers.get("Content-Disposition", "")


def test_disallowed_file_type_is_rejected():
    tester = login(TESTER)
    tester.post(f"/issues/{ISSUE}/attachments",
                data={"file": (io.BytesIO(b"MZ"), "tool.exe")}, content_type="multipart/form-data")
    assert db.query("SELECT COUNT(*) AS n FROM attachments WHERE issue_id = %s", (ISSUE,), one=True)["n"] == 0


def test_attachment_is_listed_on_issue_page():
    tester = login(TESTER)
    tester.post(f"/issues/{ISSUE}/attachments",
                data={"file": (io.BytesIO(b"screen"), "screenshot.png")}, content_type="multipart/form-data")
    assert "screenshot.png" in tester.get(f"/issues/{ISSUE}").get_data(as_text=True)


# ---- Activity history -------------------------------------------------------

def test_creation_and_comment_are_recorded():
    tester = login(TESTER)
    tester.post(f"/issues/{ISSUE}/comments", data={"body": "hello"})
    assert len(activity("commented")) == 1


def test_assignment_and_status_change_are_recorded():
    pm, dev = login(PM), login(DEV)
    pm.post(f"/issues/{ISSUE}/assign", data={"assigned_to": user_id(DEV)})
    assigned = activity("assigned")
    assert assigned and assigned[-1]["new_value"] == "Vikram Singh"
    assert assigned[-1]["old_value"] == "Unassigned"

    dev.post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    changed = activity("status_changed")
    assert changed and changed[-1]["old_value"] == "Open" and changed[-1]["new_value"] == "In Progress"
    assert changed[-1]["actor_id"] == user_id(DEV)


def test_field_edit_is_recorded_per_field():
    pm = login(PM)
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (ISSUE,), one=True)
    pm.post(f"/issues/{ISSUE}/edit", data={
        "title": "DAY2TEST renamed", "description": issue["description"], "issue_type": "Bug",
        "severity": "High", "priority": "P1", "steps_to_reproduce": "1. Click",
        "expected_result": "ok", "actual_result": "fails",
    })
    rows = [r for r in activity("updated") if r["field_name"] == "Priority"]
    assert rows and rows[-1]["old_value"] == "P2" and rows[-1]["new_value"] == "P1"
    titles = [r for r in activity("updated") if r["field_name"] == "Title"]
    assert titles and titles[-1]["new_value"] == "DAY2TEST renamed"


# ---- Workflow still enforced (Day 4 preview, must not regress) -------------

def test_invalid_transition_is_rejected_and_not_logged():
    pm = login(PM)
    pm.post(f"/issues/{ISSUE}/assign", data={"assigned_to": user_id(DEV)})
    before = len(activity("status_changed"))
    login(DEV).post(f"/issues/{ISSUE}/status", data={"status": "Closed"})
    status = db.query("SELECT status FROM issues WHERE issue_id = %s", (ISSUE,), one=True)["status"]
    assert status == "Open"
    assert len(activity("status_changed")) == before
