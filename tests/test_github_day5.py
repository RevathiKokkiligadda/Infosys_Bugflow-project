"""Milestone 3, Day 5: GitHub webhook, commit linking, commit API and the issue page.

Test commits use SHAs that start with d5test and are removed afterwards.
"""
import hashlib
import hmac
import json

import pytest

import app as a
import db

PM = "priya.sharma@bugflow.com"
PASSWORD = "Bug@12345"
SECRET = "test-webhook-secret"


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", SECRET)
    a.app.config["TESTING"] = True
    yield
    db.execute("DELETE FROM issue_commits WHERE commit_sha LIKE %s", ("d5test%",))
    db.execute("DELETE FROM issue_activity WHERE action = 'commit_linked' AND new_value LIKE %s", ("d5test%",))


@pytest.fixture
def issue_id():
    return db.query("SELECT issue_id FROM issues ORDER BY issue_id LIMIT 1", one=True)["issue_id"]


def push(client, commits, signature=None, event="push"):
    body = json.dumps({"ref": "refs/heads/main", "repository": {"full_name": "team/bugflow"},
                       "commits": commits}).encode()
    if signature is None:
        signature = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/github/webhook", data=body, headers={
        "Content-Type": "application/json", "X-GitHub-Event": event, "X-Hub-Signature-256": signature})


def commit(sha, message, author="Vikram Singh"):
    return {"id": sha + "0" * (40 - len(sha)), "message": message, "timestamp": "2026-11-16T10:00:00+05:30",
            "url": f"https://github.com/team/bugflow/commit/{sha}", "author": {"name": author}}


def test_missing_secret_is_reported_clearly(monkeypatch, issue_id):
    monkeypatch.delenv("GITHUB_WEBHOOK_SECRET")
    res = push(a.app.test_client(), [commit("d5test01", f"Fix {issue_id}")])
    assert res.status_code == 503


def test_wrong_signature_is_rejected(issue_id):
    res = push(a.app.test_client(), [commit("d5test02", f"Fix {issue_id}")], signature="sha256=bad")
    assert res.status_code == 401
    assert db.query("SELECT COUNT(*) AS n FROM issue_commits WHERE commit_sha LIKE 'd5test02%%'", one=True)["n"] == 0


def test_ping_event_is_answered(issue_id):
    res = push(a.app.test_client(), [], event="ping")
    assert res.status_code == 200 and res.get_json()["message"] == "pong"


def test_commit_with_issue_id_is_linked(issue_id):
    res = push(a.app.test_client(), [commit("d5test03", f"Fix login button {issue_id}")])
    assert res.status_code == 200
    assert res.get_json()["linked"] == 1
    row = db.query("SELECT * FROM issue_commits WHERE commit_sha LIKE 'd5test03%%'", one=True)
    assert row["issue_id"] == issue_id
    assert row["author"] == "Vikram Singh"
    assert row["repo"] == "team/bugflow"


def test_same_push_twice_is_not_duplicated(issue_id):
    client = a.app.test_client()
    push(client, [commit("d5test04", f"Fix {issue_id}")])
    res = push(client, [commit("d5test04", f"Fix {issue_id}")])
    assert res.get_json()["linked"] == 0
    assert db.query("SELECT COUNT(*) AS n FROM issue_commits WHERE commit_sha LIKE 'd5test04%%'", one=True)["n"] == 1


def test_commit_without_an_issue_id_is_ignored(issue_id):
    res = push(a.app.test_client(), [commit("d5test05", "Update README")])
    assert res.get_json()["linked"] == 0
    assert res.get_json()["ignored"] == 1


def test_unknown_issue_id_is_ignored():
    res = push(a.app.test_client(), [commit("d5test06", "Fix BUG-999999")])
    assert res.get_json()["linked"] == 0


def test_linking_is_recorded_in_the_history(issue_id):
    push(a.app.test_client(), [commit("d5test07", f"Fix {issue_id} crash")])
    row = db.query("SELECT * FROM issue_activity WHERE action = 'commit_linked' AND new_value LIKE 'd5test0%%' AND issue_id IS NOT NULL", one=True)
    assert row is not None and row["issue_id"] == issue_id


def test_commits_api_lists_linked_commits(issue_id):
    push(a.app.test_client(), [commit("d5test08", f"Fix {issue_id}")])
    client = a.app.test_client()
    client.post("/api/login", json={"email": PM, "password": PASSWORD})
    body = client.get(f"/api/issues/{issue_id}/commits").get_json()
    assert body["count"] >= 1
    assert any(c["commit_sha"].startswith("d5test08") for c in body["commits"])


def test_issue_page_shows_the_commit(issue_id):
    push(a.app.test_client(), [commit("d5test09", f"Fix {issue_id} login")])
    client = a.app.test_client()
    client.post("/login", data={"email": PM, "password": PASSWORD})
    html = client.get(f"/issues/{issue_id}").get_data(as_text=True)
    assert "GitHub Commits" in html
    assert "d5test0" in html  # first 7 characters of the commit SHA
