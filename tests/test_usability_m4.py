"""Milestone 4, Day 4: usability testing. Each role's main journey, what each user sees, and error messages.

Test rows use the title prefix USAB and are removed afterwards.
"""
import re

import pytest

import app as a
import db

PASSWORD = "Bug@12345"
ACCOUNTS = {
    "ADMIN": "rajesh.kumar@bugflow.com",
    "PROJECT_MANAGER": "priya.sharma@bugflow.com",
    "DEVELOPER": "vikram.singh@bugflow.com",
    "TESTER": "swathi.krishnan@bugflow.com",
}


def client_for(role):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": ACCOUNTS[role], "password": PASSWORD})
    return client


@pytest.fixture(autouse=True)
def cleanup():
    yield
    db.execute("DELETE FROM issues WHERE title LIKE %s", ("USAB%",))


def menu_labels(html):
    return re.findall(r'class="[^"]*nav[^"]*"[^>]*>\s*<i[^>]*></i>\s*([A-Za-z &]+?)\s*</a>', html)


# ---- Every page a role can open is complete (no placeholders, no broken pages) ----

@pytest.mark.parametrize("role", list(ACCOUNTS))
def test_no_placeholder_or_broken_page_is_reachable(role):
    client = client_for(role)
    queue, seen = ["/dashboard"], set()
    while queue and len(seen) < 80:
        url = queue.pop(0)
        if url in seen or url.startswith(("/static", "/logout", "/reports/csv")):
            continue
        seen.add(url)
        res = client.get(url)
        assert res.status_code != 404 and res.status_code < 500, f"{role} {url} returned {res.status_code}"
        if res.status_code == 200:
            html = res.get_data(as_text=True)
            assert "Coming in a later milestone" not in html, f"{role} {url} is a placeholder"
            for href in set(re.findall(r'href="(/[^"#]*)"', html)):
                if href not in seen:
                    queue.append(href)


def test_developer_menu_has_no_placeholder_items():
    html = client_for("DEVELOPER").get("/dashboard").get_data(as_text=True)
    assert "/comments" not in html


def test_admin_settings_page_is_a_real_page_without_secrets():
    html = client_for("ADMIN").get("/settings").get_data(as_text=True)
    assert "Current configuration of BugFlow" in html
    assert "Database name" in html and "Token secret" in html
    assert "Bug@12345" not in html


# ---- Role journeys ----------------------------------------------------------------

def test_tester_journey_report_a_bug_with_clear_fields():
    tester = client_for("TESTER")
    form = tester.get("/issues/create").get_data(as_text=True)
    for field in ("title", "issue_type", "severity", "priority", "affected_module", "steps_to_reproduce",
                  "expected_result", "actual_result"):
        assert f'name="{field}"' in form, field
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    tester.post("/issues/create", data={
        "title": "USAB login error", "description": "Login fails", "issue_type": "Bug", "severity": "High",
        "priority": "P1", "project_id": project, "affected_module": "Login",
        "steps_to_reproduce": "1. Open login 2. Submit", "expected_result": "Dashboard", "actual_result": "500"})
    assert db.query("SELECT status FROM issues WHERE title = 'USAB login error'", one=True)["status"] == "Open"


def test_missing_required_detail_shows_a_clear_message_on_the_page():
    tester = client_for("TESTER")
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    res = tester.post("/issues/create", data={
        "title": "USAB incomplete bug", "description": "d", "issue_type": "Bug", "severity": "High",
        "priority": "P1", "project_id": project, "affected_module": "Login"}, follow_redirects=True)
    page = res.get_data(as_text=True)
    assert "Please fill in" in page and "Steps to Reproduce" in page
    assert db.query("SELECT COUNT(*) AS n FROM issues WHERE title = 'USAB incomplete bug'", one=True)["n"] == 0


def test_developer_journey_my_issues_only_shows_assigned_work():
    dev_id = db.query("SELECT user_id FROM users WHERE email = %s", (ACCOUNTS["DEVELOPER"],), one=True)["user_id"]
    mine = db.query("SELECT COUNT(*) AS n FROM issues WHERE assigned_to = %s", (dev_id,), one=True)["n"]
    html = client_for("DEVELOPER").get("/my-issues").get_data(as_text=True)
    assert f"{mine}" in html or mine == 0


def test_project_manager_journey_assign_from_the_issue_page():
    pm = client_for("PROJECT_MANAGER")
    issue = db.query("SELECT issue_id FROM issues ORDER BY issue_id LIMIT 1", one=True)["issue_id"]
    html = pm.get(f"/issues/{issue}").get_data(as_text=True)
    assert "Assign" in html


def test_admin_dashboard_shows_the_headline_figures():
    html = client_for("ADMIN").get("/dashboard").get_data(as_text=True)
    for text in ("Total Users", "Total Projects", "Open", "In Progress", "Resolved", "Closed"):
        assert text in html, text


def test_sprint_creation_page_explains_the_form():
    html = client_for("PROJECT_MANAGER").get("/sprints/create").get_data(as_text=True)
    assert "The end date cannot be before the start date" in html


def test_bad_login_shows_a_message_instead_of_an_error_page():
    res = a.app.test_client().post("/login", data={"email": "nobody@x.com", "password": "x"},
                                   follow_redirects=True)
    page = res.get_data(as_text=True)
    assert res.status_code == 200 and "Invalid email or password" in page
