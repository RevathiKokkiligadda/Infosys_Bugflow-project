"""Build docs/API.md from the application's real routes (Milestone 4, Day 5).

Run from the project folder:  venv\\Scripts\\python tools\\build_api_docs.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as bugflow  # noqa: E402

PURPOSE = {
    "POST /api/login": ("Log in with email and password. Returns a token and sets the login cookie.", "Anyone"),
    "GET /api/dashboard": ("Dashboard figures for the logged-in user (the Admin sees the full analytics).", "Any logged-in user"),
    "GET /api/issues": ("List issues, newest first, with paging.", "Any logged-in user (Developers see their own)"),
    "POST /api/issues": ("Create an issue. Required fields for its type must be filled in.", "Admin, Project Manager, Tester, Developer"),
    "GET /api/issues/<issue_id>": ("View one issue.", "Any logged-in user with access to the issue"),
    "PUT /api/issues/<issue_id>": ("Update an issue. Required fields for its type must be filled in.", "Admin, Project Manager, Tester (own reports)"),
    "DELETE /api/issues/<issue_id>": ("Delete an issue.", "Admin, Project Manager"),
    "GET /api/issues/<issue_id>/commits": ("List the GitHub commits linked to an issue.", "Any logged-in user"),
    "POST /api/issues/<issue_id>/assign": ("Assign an issue to a Developer (body: assigned_to, or null to unassign).", "Admin, Project Manager"),
    "POST /api/issues/<issue_id>/status": ("Change the status (body: status). Moves follow the workflow rules.", "Users allowed to make the move"),
    "GET /api/projects/<project_id>/issues": ("All issues of one project.", "Any logged-in user (Developers see their own)"),
    "GET /api/reports/summary": ("Counts by status, priority, severity and type. Optional project_id.", "Admin, Project Manager"),
    "GET /api/analytics/summary": ("Totals, completion rate, resolution time and defects by module.", "Admin, Project Manager"),
    "GET /api/analytics/trend": ("Created and resolved issues per month. Optional months (1 to 36).", "Admin, Project Manager"),
    "GET /api/analytics/projects": ("Total, pending and completed issues per project.", "Admin, Project Manager"),
    "POST /github/webhook": ("Receives GitHub push events. Links commits, and moves 'Fixes BUG-xxx' issues to Testing.", "GitHub (signed with the webhook secret)"),
}

BODY_NOTES = {
    "POST /api/login": 'Body: {"email": "...", "password": "..."}',
    "POST /api/issues": 'Body: {"title", "description", "project_id", "issue_type", "severity", "priority", + type fields}',
    "PUT /api/issues/<issue_id>": 'Body: any of {"title", "description", "priority", "severity", "issue_type", type fields}',
    "POST /api/issues/<issue_id>/assign": 'Body: {"assigned_to": "USR-005"} or {"assigned_to": null}',
    "POST /api/issues/<issue_id>/status": 'Body: {"status": "In Progress"}',
}


def main():
    lines = ["# BugFlow API Reference", "",
             "Generated from the application's routes by tools/build_api_docs.py.", "",
             "All endpoints return JSON. Errors have the form {\"error\": \"message\"} with an HTTP status code:",
             "400 (bad request), 401 (not logged in), 403 (no permission), 404 (not found), 405 (wrong method), 500 (server error).", "",
             "Authentication: log in with POST /api/login. The token is stored in a cookie named jwt_token, "
             "which later requests send automatically. A token can also be sent as an Authorization: Bearer header.", "",
             "| Method | Endpoint | Purpose | Who can use it |", "|---|---|---|---|"]
    rows = []
    for rule in bugflow.app.url_map.iter_rules():
        if not rule.rule.startswith(("/api", "/github")):
            continue
        for method in sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS")):
            description, audience = PURPOSE.get(f"{method} {rule.rule}", ("See the code", ""))
            rows.append((rule.rule, method, description, audience))
    for rule, method, description, audience in sorted(rows, key=lambda r: (r[0], r[1])):
        lines.append(f"| {method} | {rule} | {description} | {audience} |")
    lines += ["", "## Request bodies", ""]
    for key, value in BODY_NOTES.items():
        lines.append(f"- **{key}**: {value}")
    lines += ["", "## Example", "",
              "    curl -X POST http://localhost:5000/api/login -H \"Content-Type: application/json\" \\",
              "         -d \"{\\\"email\\\":\\\"priya.sharma@bugflow.com\\\",\\\"password\\\":\\\"Bug@12345\\\"}\"", "",
              "    curl http://localhost:5000/api/issues -b \"jwt_token=PASTE_TOKEN_HERE\""]
    out = Path(__file__).resolve().parent.parent / "docs" / "API.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} with {len(lines)} lines")


if __name__ == "__main__":
    main()
