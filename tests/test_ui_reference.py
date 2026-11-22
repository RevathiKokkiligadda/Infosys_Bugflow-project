"""Issue page checks against the Day 2 reference: comments with author and date, attachments tab,
activity history with dates, and the status workflow card.

Runs against the real BugFlow database. Test data uses the issue id UIREF-1 and is removed afterwards.
"""
import io
import os
import re

import pytest

import app as a
import db

TESTER = "swathi.krishnan@bugflow.com"
PM = "priya.sharma@bugflow.com"
PASSWORD = "Bug@12345"
ISSUE = "UIREF-1"
DATE = re.compile(r"[A-Z][a-z]{2} \d{2}, \d{4} \d{2}:\d{2} [AP]M")


def login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


@pytest.fixture(autouse=True)
def issue():
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))
    db.execute(
        """INSERT INTO issues (issue_id, title, description, issue_type, severity, priority, status,
                               project_id, reported_by, created_date)
           VALUES (%s, 'UIREF login page', 'ref', 'Bug', 'High', 'P1', 'Open',
                   (SELECT project_id FROM projects ORDER BY project_id LIMIT 1),
                   (SELECT user_id FROM users WHERE email = %s), CURRENT_DATE)""",
        (ISSUE, TESTER))
    db.execute("INSERT INTO issue_activity (issue_id, actor_id, action, created_at) "
               "SELECT %s, reported_by, 'created', now() FROM issues WHERE issue_id = %s", (ISSUE, ISSUE))
    yield
    for row in db.query("SELECT stored_name FROM attachments WHERE issue_id = %s", (ISSUE,)):
        path = os.path.join(a.app.config["UPLOAD_FOLDER"], row["stored_name"])
        if os.path.exists(path):
            os.remove(path)
    db.execute("DELETE FROM issues WHERE issue_id = %s", (ISSUE,))


def test_page_has_tabs_with_counts_and_the_workflow_card():
    page = login(PM).get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "Comments (0)" in page
    assert "Attachments (0)" in page
    assert "Activity History" in page
    assert "Status Workflow" in page
    for step in ["Open", "In Progress", "Testing", "Resolved", "Closed"]:
        assert f'data-step="{step}"' in page


def test_history_starts_with_the_created_entry_and_a_date():
    page = login(PM).get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "Issue created by" in page
    assert DATE.search(page)


def test_comment_shows_author_and_date():
    login(TESTER).post(f"/issues/{ISSUE}/comments", data={"body": "Checked the logs"})
    page = login(PM).get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "Checked the logs" in page
    assert "Swathi Krishnan" in page
    assert DATE.search(page)
    assert "Comment added by" in page


def test_status_change_is_written_in_history_with_date():
    login(PM).post(f"/issues/{ISSUE}/assign", data={"assigned_to": db.query(
        "SELECT user_id FROM users WHERE email = 'vikram.singh@bugflow.com'", one=True)["user_id"]})
    login(PM).post(f"/issues/{ISSUE}/status", data={"status": "In Progress"})
    page = login(PM).get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "Status changed from" in page and "In Progress" in page
    assert "Assigned to" in page


def test_attachment_tab_shows_size_date_and_uploader():
    tester = login(TESTER)
    res = tester.post(f"/issues/{ISSUE}/attachments",
                      data={"file": (io.BytesIO(b"x" * 3000), "login_error.log")},
                      content_type="multipart/form-data")
    assert res.headers["Location"].endswith("#attachments")
    page = login(PM).get(f"/issues/{ISSUE}").get_data(as_text=True)
    assert "login_error.log" in page
    assert re.search(r"\d+ KB\s*&middot;\s*[A-Z][a-z]{2} \d{2}, \d{4}", page)
    assert "Attachments (1)" in page
