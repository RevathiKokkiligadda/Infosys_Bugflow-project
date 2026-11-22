"""Day 1 checks: type-specific fields, required fields per type, and the list/detail display.

Runs against the real BugFlow database. Test rows use the title prefix DAY1TEST and are removed afterwards.
"""
import pytest

import app as a
import db

TESTER = "swathi.krishnan@bugflow.com"
PASSWORD = "Bug@12345"


@pytest.fixture(autouse=True)
def cleanup():
    yield
    db.execute("DELETE FROM issues WHERE title LIKE %s", ("DAY1TEST%",))


@pytest.fixture
def tester():
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": TESTER, "password": PASSWORD})
    return client


def project_id():
    return db.query("SELECT project_id FROM projects ORDER BY project_id LIMIT 1", one=True)["project_id"]


def form(title, issue_type, **extra):
    data = {
        "title": title, "description": "details", "project_id": project_id(),
        "issue_type": issue_type, "severity": "High", "priority": "P2",
        "affected_module": "Login", "assigned_to": "",
    }
    data.update(extra)
    return data


def issue_by_title(title):
    return db.query("SELECT * FROM issues WHERE title = %s ORDER BY issue_id DESC", (title,), one=True)


def count_by_title(title):
    return db.query("SELECT COUNT(*) AS n FROM issues WHERE title = %s", (title,), one=True)["n"]


# ---- Bug -------------------------------------------------------------------

def test_bug_without_steps_is_rejected(tester):
    tester.post("/issues/create", data=form("DAY1TEST bug missing", "Bug"))
    assert count_by_title("DAY1TEST bug missing") == 0


def test_bug_saves_its_details(tester):
    tester.post("/issues/create", data=form(
        "DAY1TEST bug full", "Bug",
        steps_to_reproduce="1. Open login\n2. Click Login",
        expected_result="Dashboard opens", actual_result="Error 500",
        environment="Windows 11"))
    row = issue_by_title("DAY1TEST bug full")
    assert row["steps_to_reproduce"].startswith("1. Open login")
    assert row["expected_result"] == "Dashboard opens"
    assert row["actual_result"] == "Error 500"
    assert row["environment"] == "Windows 11"
    detail = tester.get(f"/issues/{row['issue_id']}").get_data(as_text=True)
    assert "Error 500" in detail


# ---- Enhancement -----------------------------------------------------------

def test_enhancement_requires_expected_benefit(tester):
    tester.post("/issues/create", data=form("DAY1TEST enh missing", "Enhancement"))
    assert count_by_title("DAY1TEST enh missing") == 0


def test_enhancement_saves_and_clears_bug_fields(tester):
    tester.post("/issues/create", data=form(
        "DAY1TEST enh ok", "Enhancement",
        expected_benefit="Faster reports", acceptance_criteria="Report loads in 2 seconds",
        steps_to_reproduce="should be ignored"))
    row = issue_by_title("DAY1TEST enh ok")
    assert row["expected_benefit"] == "Faster reports"
    assert row["acceptance_criteria"] == "Report loads in 2 seconds"
    assert row["steps_to_reproduce"] is None


# ---- Technical Debt --------------------------------------------------------

def test_technical_debt_requires_reason(tester):
    tester.post("/issues/create", data=form("DAY1TEST debt missing", "Technical Debt"))
    assert count_by_title("DAY1TEST debt missing") == 0


def test_technical_debt_saves_reason_and_impact(tester):
    tester.post("/issues/create", data=form(
        "DAY1TEST debt ok", "Technical Debt",
        debt_reason="Copy-pasted validation", debt_impact="Bugs fixed twice"))
    row = issue_by_title("DAY1TEST debt ok")
    assert row["debt_reason"] == "Copy-pasted validation"
    assert row["debt_impact"] == "Bugs fixed twice"


# ---- Feature Request -------------------------------------------------------

def test_feature_request_requires_business_impact(tester):
    tester.post("/issues/create", data=form("DAY1TEST feat missing", "Feature Request"))
    assert count_by_title("DAY1TEST feat missing") == 0
    tester.post("/issues/create", data=form("DAY1TEST feat ok", "Feature Request",
                                            business_impact="Saves 2 hours a week"))
    assert issue_by_title("DAY1TEST feat ok")["business_impact"] == "Saves 2 hours a week"


# ---- Editing ----------------------------------------------------------------

def test_changing_type_clears_old_fields(tester):
    tester.post("/issues/create", data=form(
        "DAY1TEST switch", "Bug",
        steps_to_reproduce="step", expected_result="x", actual_result="y"))
    row = issue_by_title("DAY1TEST switch")
    tester.post(f"/issues/{row['issue_id']}/edit", data=form(
        "DAY1TEST switch", "Technical Debt", debt_reason="Old code"))
    row = issue_by_title("DAY1TEST switch")
    assert row["issue_type"] == "Technical Debt"
    assert row["debt_reason"] == "Old code"
    assert row["steps_to_reproduce"] is None
    assert row["expected_result"] is None


# ---- Display ----------------------------------------------------------------

def test_issue_list_shows_affected_module(tester):
    tester.post("/issues/create", data=form(
        "DAY1TEST listed", "Bug", steps_to_reproduce="s", expected_result="e",
        actual_result="a", affected_module="Payment"))
    html = tester.get("/issues?search=DAY1TEST listed").get_data(as_text=True)
    assert "<th>Module</th>" in html
    assert "Payment" in html


# ---- JSON API ---------------------------------------------------------------

def test_api_create_enforces_required_fields(tester):
    res = tester.post("/api/issues", json={
        "title": "DAY1TEST api bug", "description": "d", "project_id": project_id(), "issue_type": "Bug"})
    assert res.status_code == 400
    assert "Steps to Reproduce" in res.get_json()["fields"]
    res = tester.post("/api/issues", json={
        "title": "DAY1TEST api bug", "description": "d", "project_id": project_id(), "issue_type": "Bug",
        "steps_to_reproduce": "s", "expected_result": "e", "actual_result": "a"})
    assert res.status_code == 201
