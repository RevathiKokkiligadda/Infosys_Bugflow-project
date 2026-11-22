"""Milestone 3, Day 6: issue status synchronisation from commits, and the CI workflow file."""
import hashlib
import hmac
import json
import pathlib

import pytest

import app as a
import db

SECRET = "test-webhook-secret"
IDS = ["BUG-990001", "BUG-990002", "BUG-990003", "BUG-990004"]


@pytest.fixture(autouse=True)
def issues(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", SECRET)
    a.app.config["TESTING"] = True
    statuses = {"BUG-990001": "In Progress", "BUG-990002": "Open",
                "BUG-990003": "Testing", "BUG-990004": "In Progress"}
    for issue_id, status in statuses.items():
        db.execute(
            """INSERT INTO issues (issue_id, title, description, issue_type, severity, priority, status,
                                   project_id, reported_by, created_date)
               VALUES (%s, 'DAY6 sync test', 'd', 'Bug', 'High', 'P2', %s,
                       (SELECT project_id FROM projects ORDER BY project_id LIMIT 1),
                       (SELECT user_id FROM users LIMIT 1), CURRENT_DATE)""", (issue_id, status))
    yield
    db.execute("DELETE FROM issue_commits WHERE issue_id = ANY(%s)", (IDS,))
    db.execute("DELETE FROM issue_activity WHERE issue_id = ANY(%s)", (IDS,))
    db.execute("DELETE FROM issues WHERE issue_id = ANY(%s)", (IDS,))


def status_of(issue_id):
    return db.query("SELECT status FROM issues WHERE issue_id = %s", (issue_id,), one=True)["status"]


def push(message, sha):
    commit = {"id": sha + "0" * (40 - len(sha)), "message": message,
              "timestamp": "2026-11-22T10:00:00+05:30", "url": "https://github.com/x/y/commit/" + sha,
              "author": {"name": "Test Developer"}}
    body = json.dumps({"repository": {"full_name": "x/y"}, "commits": [commit]}).encode()
    signature = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return a.app.test_client().post("/github/webhook", data=body, headers={
        "Content-Type": "application/json", "X-GitHub-Event": "push", "X-Hub-Signature-256": signature})


def test_fixes_moves_in_progress_issue_to_testing():
    push("Fixes BUG-990001 login crash", "d6sync01")
    assert status_of("BUG-990001") == "Testing"


def test_the_change_is_recorded_in_the_history():
    push("Fixes BUG-990001 login crash", "d6sync02")
    row = db.query("SELECT * FROM issue_activity WHERE issue_id = 'BUG-990001' AND action = 'automation'", one=True)
    assert row is not None
    assert row["new_value"].startswith("Moved to Testing by commit d6sync0")


def test_open_issue_is_not_moved():
    push("Fixes BUG-990002", "d6sync03")
    assert status_of("BUG-990002") == "Open"


def test_issue_already_in_testing_is_not_changed():
    push("Fixes BUG-990003", "d6sync04")
    assert status_of("BUG-990003") == "Testing"


def test_mention_without_a_fix_word_does_not_change_status():
    push("Refactor login code, see BUG-990004", "d6sync05")
    assert status_of("BUG-990004") == "In Progress"


def test_repeating_the_same_push_does_not_log_twice():
    push("Fixes BUG-990001", "d6sync06")
    push("Fixes BUG-990001", "d6sync06")
    rows = db.query("SELECT COUNT(*) AS n FROM issue_activity WHERE issue_id = 'BUG-990001' AND action = 'automation'", one=True)
    assert rows["n"] == 1


def test_still_links_the_commit_as_before():
    push("Fixes BUG-990001 login crash", "d6sync07")
    assert db.query("SELECT COUNT(*) AS n FROM issue_commits WHERE issue_id = 'BUG-990001'", one=True)["n"] == 1


def test_ci_workflow_file_runs_the_tests():
    path = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "tests.yml"
    text = path.read_text(encoding="utf-8")
    assert "python -m pytest" in text
    assert "postgres:16" in text
    assert "python import_data.py" in text
    assert "pip install -r requirements.txt" in text
