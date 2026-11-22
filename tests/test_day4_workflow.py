"""Day 4 checks: lifecycle transitions, validation, role rules, automatic actions and history.

Runs against the real BugFlow database. Test data uses ids starting with DAY4 and is removed afterwards.
"""
import pytest

import app as a
import db

PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
TESTER = "swathi.krishnan@bugflow.com"
PASSWORD = "Bug@12345"
ISSUE = "DAY4-W1"


def login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def user_id(email):
    return db.query("SELECT user_id FROM users WHERE email = %s", (email,), one=True)["user_id"]


def set_state(status, assignee_email=DEV):
    db.execute(
        """UPDATE issues SET status = %s, assigned_to = %s, resolution_date = NULL, closed_date = NULL
           WHERE issue_id = %s""", (status, user_id(assignee_email), ISSUE))


def current():
    return db.query("SELECT * FROM issues WHERE issue_id = %s", (ISSUE,), one=True)


def status_history():
    return db.query("SELECT old_value, new_value, actor_id, created_at FROM issue_activity "
                    "WHERE issue_id = %s AND action = 'status_changed' ORDER BY activity_id", (ISSUE,))


@pytest.fixture(autouse=True)
def issue():
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))
    db.execute(
        """INSERT INTO issues (issue_id, title, description, issue_type, severity, priority, status,
                               project_id, reported_by, assigned_to, created_date)
           VALUES (%s, 'DAY4TEST workflow', 'test', 'Bug', 'High', 'P2', 'Open',
                   (SELECT project_id FROM projects ORDER BY project_id LIMIT 1), %s, %s, CURRENT_DATE)""",
        (ISSUE, user_id(TESTER), user_id(DEV)))
    yield
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))


# ---- Full lifecycle -----------------------------------------------------------

def test_full_lifecycle_open_to_closed_is_accepted_and_recorded():
    dev, tester, pm = login(DEV), login(TESTER), login(PM)
    dev.post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    dev.post(f"/issues/{ISSUE}/status", data={"status": "Testing"})
    tester.post(f"/issues/{ISSUE}/status", data={"status": "Resolved"})
    pm.post(f"/issues/{ISSUE}/status", data={"status": "Closed"})
    assert current()["status"] == "Closed"
    moves = [(h["old_value"], h["new_value"]) for h in status_history()]
    assert moves == [("Open", "In Progress"), ("In Progress", "Testing"),
                     ("Testing", "Resolved"), ("Resolved", "Closed")]
    assert all(h["created_at"] is not None for h in status_history())


def test_resolved_and_closed_dates_are_set_automatically():
    tester, pm = login(TESTER), login(PM)
    set_state("Testing")
    tester.post(f"/issues/{ISSUE}/status", data={"status": "Resolved"})
    row = current()
    assert row["resolution_date"] is not None and row["closed_date"] is None
    pm.post(f"/issues/{ISSUE}/status", data={"status": "Closed"})
    assert current()["closed_date"] is not None


# ---- Invalid transitions are rejected ----------------------------------------

@pytest.mark.parametrize("start, target", [
    ("Open", "Testing"),         # skips In Progress
    ("Open", "Resolved"),
    ("Open", "Closed"),
    ("In Progress", "Resolved"), # skips Testing
    ("Testing", "Closed"),       # skips Resolved
    ("Resolved", "Open"),        # no going back to Open
    ("Closed", "Open"),          # Closed is final
])
def test_invalid_transitions_are_rejected(start, target):
    set_state(start)
    before = len(status_history())
    login(PM).post(f"/issues/{ISSUE}/status", data={"status": target})
    assert current()["status"] == start
    assert len(status_history()) == before


# ---- Role rules --------------------------------------------------------------

def test_developer_cannot_resolve_an_issue():
    set_state("Testing")
    login(DEV).post(f"/issues/{ISSUE}/status", data={"status": "Resolved"})
    assert current()["status"] == "Testing"


def test_tester_cannot_start_work():
    set_state("Open")
    login(TESTER).post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    assert current()["status"] == "Open"


def test_developer_cannot_change_someone_elses_issue():
    set_state("Open", assignee_email=PM)
    login(DEV).post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    assert current()["status"] == "Open"


# ---- Automatic actions -------------------------------------------------------

def test_sending_back_for_rework_adds_an_automatic_note():
    set_state("Testing")
    login(TESTER).post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    assert current()["status"] == "In Progress"
    notes = db.query("SELECT new_value FROM issue_activity WHERE issue_id = %s AND action = 'automation'",
                     (ISSUE,))
    assert notes and "rework" in notes[-1]["new_value"]


# ---- JSON API uses the same rules ---------------------------------------------

def test_api_accepts_valid_and_rejects_invalid_transitions():
    dev = login(DEV)
    bad = dev.post(f"/api/issues/{ISSUE}/status", json={"status": "Closed"})
    assert bad.status_code == 400 and "Cannot move" in bad.get_json()["error"]
    good = dev.post(f"/api/issues/{ISSUE}/status", json={"status": "In Progress"})
    assert good.status_code == 200
    assert current()["status"] == "In Progress"
    assert status_history()[-1]["new_value"] == "In Progress"


def test_api_sets_resolution_date_like_the_form_does():
    set_state("Testing")
    login(TESTER).post(f"/api/issues/{ISSUE}/status", json={"status": "Resolved"})
    assert current()["resolution_date"] is not None
