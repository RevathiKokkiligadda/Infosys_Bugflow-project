"""GitHub integration (Milestone 3, Day 5).

GitHub sends a "push" event to /github/webhook when code is pushed. Every commit whose message
mentions an issue ID (for example "Fix login button BUG-00012") is linked to that issue.
"""
import hashlib
import hmac
import os
import re

from flask import Blueprint, jsonify, request

import db
from activity import log_activity
from auth import login_required

github_bp = Blueprint("github_bp", __name__)

ISSUE_REFERENCE = re.compile(r"\bBUG-\d+\b")
# Commit words that mean the work is ready to test, e.g. "Fixes BUG-00012".
FIX_REFERENCE = re.compile(r"\b(?:fix(?:es|ed)?|resolve[sd]?|close[sd]?)\s+(BUG-\d+)\b", re.IGNORECASE)


def _secret():
    return os.getenv("GITHUB_WEBHOOK_SECRET", "")


def _signature_ok(raw_body, signature_header):
    """GitHub signs the body with the shared secret (HMAC-SHA256). Check it before trusting the request."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(_secret().encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def _sync_status(issue_id, sha):
    """Move an In Progress issue to Testing when a commit says it is fixed.
    Other statuses are left alone, so the normal workflow rules still apply."""
    moved = db.execute(
        "UPDATE issues SET status = 'Testing', updated_date = CURRENT_DATE "
        "WHERE issue_id = %s AND status = 'In Progress'", (issue_id,))
    if moved:
        log_activity(issue_id, None, "status_changed", "Status", "In Progress", "Testing")
        log_activity(issue_id, None, "automation", "Status", "In Progress",
                     f"Moved to Testing by commit {sha[:7]}")
    return bool(moved)


@github_bp.route("/github/webhook", methods=["POST"])
def github_webhook():
    if not _secret():
        return jsonify({"error": "GITHUB_WEBHOOK_SECRET is not set in .env"}), 503
    if not _signature_ok(request.get_data(), request.headers.get("X-Hub-Signature-256", "")):
        return jsonify({"error": "Invalid signature"}), 401

    event = request.headers.get("X-GitHub-Event", "")
    if event == "ping":
        return jsonify({"message": "pong"}), 200
    if event != "push":
        return jsonify({"message": f"Event '{event}' is not used"}), 200

    payload = request.get_json(silent=True) or {}
    repo = (payload.get("repository") or {}).get("full_name", "")
    linked = ignored = 0
    for commit in payload.get("commits", []):
        sha = commit.get("id", "")
        message = commit.get("message", "") or ""
        author = (commit.get("author") or {}).get("name", "")
        url = commit.get("url", "")
        timestamp = commit.get("timestamp") or None
        for fixed_id in sorted(set(FIX_REFERENCE.findall(message))):
            _sync_status(fixed_id, sha)
        issue_ids = sorted(set(ISSUE_REFERENCE.findall(message)))
        if not issue_ids:
            ignored += 1
            continue
        for issue_id in issue_ids:
            if not db.query("SELECT 1 AS x FROM issues WHERE issue_id = %s", (issue_id,), one=True):
                ignored += 1
                continue
            added = db.execute(
                """INSERT INTO issue_commits (issue_id, commit_sha, message, author, commit_url, repo, committed_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (issue_id, commit_sha) DO NOTHING""",
                (issue_id, sha, message, author, url, repo, timestamp))
            if added:
                linked += 1
                log_activity(issue_id, None, "commit_linked", "GitHub", None,
                             f"{sha[:7]} {message.splitlines()[0] if message else ''}")
    return jsonify({"linked": linked, "ignored": ignored}), 200


@github_bp.route("/api/issues/<issue_id>/commits", methods=["GET"])
@login_required
def api_issue_commits(issue_id):
    if not db.query("SELECT 1 AS x FROM issues WHERE issue_id = %s", (issue_id,), one=True):
        return jsonify({"error": "Issue not found"}), 404
    rows = db.query("""SELECT commit_sha, message, author, commit_url, repo, committed_at
                       FROM issue_commits WHERE issue_id = %s
                       ORDER BY committed_at DESC NULLS LAST, commit_id DESC""", (issue_id,))
    return jsonify({"issue_id": issue_id, "count": len(rows), "commits": rows})
