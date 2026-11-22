"""Day 3 checks: sprint creation, backlog, sprint assignment, and the sprint board.

Runs against the real BugFlow database. Test data uses ids starting with DAY3 and is removed afterwards.
"""
import re

import pytest

import app as a
import db

PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
TESTER = "swathi.krishnan@bugflow.com"
PASSWORD = "Bug@12345"


def login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def user_id(email):
    return db.query("SELECT user_id FROM users WHERE email = %s", (email,), one=True)["user_id"]


def make_issue(issue_id, title, status="Open", sprint=None, assignee=None):
    db.execute(
        """INSERT INTO issues (issue_id, title, description, issue_type, severity, priority, status,
                               project_id, reported_by, assigned_to, sprint_id, created_date)
           VALUES (%s, %s, 'test', 'Bug', 'High', 'P2', %s,
                   (SELECT project_id FROM projects ORDER BY project_id LIMIT 1), %s, %s, %s, CURRENT_DATE)""",
        (issue_id, title, status, user_id(TESTER), assignee, sprint),
    )


@pytest.fixture(autouse=True)
def cleanup():
    yield
    db.execute("DELETE FROM issues WHERE issue_id LIKE 'DAY3-%%'")
    db.execute("DELETE FROM sprints WHERE name LIKE %s", ("DAY3TEST%",))


def sprint_named(name):
    return db.query("SELECT * FROM sprints WHERE name = %s", (name,), one=True)


def column(html, key):
    """HTML of one board column (todo, progress or done)."""
    start = html.index(f'id="col-{key}"')
    order = ["todo", "progress", "done"]
    later = [html.index(f'id="col-{k}"') for k in order[order.index(key) + 1:] if f'id="col-{k}"' in html]
    end = min(later) if later else len(html)
    return html[start:end]


# ---- Sprint creation ----------------------------------------------------------

def test_manager_creates_sprint_with_dates():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST sprint one",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST sprint one")
    assert sprint is not None
    assert str(sprint["start_date"]) == "2026-11-02" and str(sprint["end_date"]) == "2026-11-15"


def test_end_before_start_is_rejected():
    login(PM).post("/sprints/create", data={"name": "DAY3TEST bad dates",
                                            "start_date": "2026-11-15", "end_date": "2026-11-02"})
    assert sprint_named("DAY3TEST bad dates") is None


def test_developer_cannot_create_sprint():
    login(DEV).post("/sprints/create", data={"name": "DAY3TEST by dev",
                                             "start_date": "2026-11-02", "end_date": "2026-11-15"})
    assert sprint_named("DAY3TEST by dev") is None


# ---- Backlog and assignment ---------------------------------------------------

def test_backlog_lists_issues_not_in_a_sprint():
    make_issue("DAY3-B1", "DAY3TEST backlog item")
    make_issue("DAY3-B2", "DAY3TEST already planned", sprint=None)
    html = login(PM).get("/backlog").get_data(as_text=True)
    assert "DAY3-B1" in html and "DAY3TEST backlog item" in html


def test_selected_issues_are_moved_into_sprint_and_logged():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST planning",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST planning")
    make_issue("DAY3-P1", "DAY3TEST plan one")
    make_issue("DAY3-P2", "DAY3TEST plan two")
    make_issue("DAY3-P3", "DAY3TEST left out")
    pm.post("/backlog/assign", data={"sprint_id": sprint["sprint_id"],
                                     "issue_ids": ["DAY3-P1", "DAY3-P2"]})
    rows = db.query("SELECT issue_id, sprint_id FROM issues WHERE issue_id LIKE 'DAY3-P%%' ORDER BY issue_id")
    assert {r["issue_id"]: r["sprint_id"] for r in rows} == {
        "DAY3-P1": sprint["sprint_id"], "DAY3-P2": sprint["sprint_id"], "DAY3-P3": None}
    logged = db.query("SELECT issue_id FROM issue_activity WHERE action = 'sprint_assigned' "
                      "AND new_value = %s ORDER BY issue_id", (sprint["name"],))
    assert [r["issue_id"] for r in logged] == ["DAY3-P1", "DAY3-P2"]


def test_developer_cannot_plan_sprints():
    make_issue("DAY3-D1", "DAY3TEST dev attempt")
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST dev target",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST dev target")
    login(DEV).post("/backlog/assign", data={"sprint_id": sprint["sprint_id"], "issue_ids": ["DAY3-D1"]})
    assert db.query("SELECT sprint_id FROM issues WHERE issue_id = 'DAY3-D1'", one=True)["sprint_id"] is None


# ---- Sprint board -------------------------------------------------------------

def test_board_places_issues_in_the_right_columns_and_follows_status_changes():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST board",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST board")
    make_issue("DAY3-K1", "DAY3TEST open item", status="Open", sprint=sprint["sprint_id"], assignee=user_id(DEV))
    make_issue("DAY3-K2", "DAY3TEST doing item", status="In Progress", sprint=sprint["sprint_id"], assignee=user_id(DEV))
    make_issue("DAY3-K3", "DAY3TEST resolved item", status="Testing", sprint=sprint["sprint_id"], assignee=user_id(DEV))

    html = pm.get(f"/sprints/{sprint['sprint_id']}/board").get_data(as_text=True)
    assert "DAY3-K1" in column(html, "todo")
    assert "DAY3-K2" in column(html, "progress")
    assert "DAY3-K3" in column(html, "progress")  # Testing sits under In Progress

    # Move the Testing item to Resolved through the board's status form; it should move to Done.
    pm.post("/issues/DAY3-K3/status", data={"status": "Resolved",
                                            "return_to": f"/sprints/{sprint['sprint_id']}/board"})
    html = pm.get(f"/sprints/{sprint['sprint_id']}/board").get_data(as_text=True)
    assert "DAY3-K3" in column(html, "done")
    assert "DAY3-K3" not in column(html, "progress")


def test_board_counts_pending_and_completed():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST counts",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST counts")
    make_issue("DAY3-C1", "DAY3TEST c1", status="Open", sprint=sprint["sprint_id"])
    make_issue("DAY3-C2", "DAY3TEST c2", status="Closed", sprint=sprint["sprint_id"])
    html = pm.get(f"/sprints/{sprint['sprint_id']}/board").get_data(as_text=True)
    assert 'data-pending="1"' in html and 'data-completed="1"' in html and 'data-total="2"' in html


def test_remove_from_sprint_returns_issue_to_backlog():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST remove",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    sprint = sprint_named("DAY3TEST remove")
    make_issue("DAY3-R1", "DAY3TEST removable", sprint=sprint["sprint_id"])
    pm.post(f"/sprints/{sprint['sprint_id']}/remove/DAY3-R1")
    assert db.query("SELECT sprint_id FROM issues WHERE issue_id = 'DAY3-R1'", one=True)["sprint_id"] is None


def test_sprint_list_shows_the_sprint():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST listed",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    assert "DAY3TEST listed" in pm.get("/sprints").get_data(as_text=True)


def test_sprints_page_is_the_real_sprint_list_not_a_placeholder():
    page = login(PM).get("/sprints").get_data(as_text=True)
    assert "All sprints" in page
    assert "Coming in a later milestone" not in page


def test_backlog_shows_sprint_selector_when_a_sprint_exists():
    pm = login(PM)
    pm.post("/sprints/create", data={"name": "DAY3TEST selector",
                                     "start_date": "2026-11-02", "end_date": "2026-11-15"})
    page = pm.get("/backlog").get_data(as_text=True)
    assert 'name="sprint_id"' in page and "DAY3TEST selector" in page


def test_backlog_points_to_create_sprint_when_none_exist():
    db.execute("UPDATE issues SET sprint_id = NULL WHERE sprint_id IS NOT NULL")
    db.execute("DELETE FROM sprints WHERE name NOT LIKE %s", ("DAY3TEST%",))
    saved = db.query("SELECT COUNT(*) AS n FROM sprints", one=True)["n"]
    if saved == 0:
        page = login(PM).get("/backlog").get_data(as_text=True)
        assert "Create a sprint first" in page

