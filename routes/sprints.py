"""Sprints, backlog and sprint board (Milestone 2, Day 3)."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db
import permissions as perms
from activity import log_activity
from auth import get_current_user, login_required

sprints_bp = Blueprint("sprints_bp", __name__)

# Board columns and the statuses shown in each one.
BOARD_COLUMNS = [
    ("todo", "To Do", ["Open"]),
    ("progress", "In Progress", ["In Progress", "Testing"]),
    ("done", "Done", ["Resolved", "Closed"]),
]
COMPLETED_STATUSES = ("Resolved", "Closed")


def _next_sprint_id():
    row = db.query(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(sprint_id FROM 5) AS INTEGER)), 0) + 1 AS n "
        "FROM sprints WHERE sprint_id ~ '^SPR-[0-9]+$'", one=True)
    return f"SPR-{row['n']:03d}"


@sprints_bp.route("/sprints")
@login_required
def sprint_list():
    user = get_current_user()
    sprints = db.query("""
        SELECT s.sprint_id, s.name, s.start_date, s.end_date,
               COUNT(i.issue_id) AS total,
               COUNT(i.issue_id) FILTER (WHERE i.status IN ('Resolved', 'Closed')) AS completed,
               COUNT(i.issue_id) FILTER (WHERE i.status NOT IN ('Resolved', 'Closed')) AS pending
        FROM sprints s
        LEFT JOIN issues i ON i.sprint_id = s.sprint_id
        GROUP BY s.sprint_id, s.name, s.start_date, s.end_date
        ORDER BY s.start_date DESC, s.sprint_id
    """)
    return render_template("sprints_list.html", sprints=sprints,
                           can_manage=perms.can_manage_sprints(user))


@sprints_bp.route("/sprints/create", methods=["GET", "POST"])
@login_required
def sprint_create():
    user = get_current_user()
    if not perms.can_manage_sprints(user):
        flash("Only Admins and Project Managers can create sprints.", "danger")
        return redirect(url_for("sprints_bp.sprint_list"))

    if request.method == "GET":
        return render_template("sprint_create.html")

    name = (request.form.get("name") or "").strip()
    try:
        start = date.fromisoformat(request.form.get("start_date") or "")
        end = date.fromisoformat(request.form.get("end_date") or "")
    except ValueError:
        flash("Enter a valid start date and end date.", "danger")
        return redirect(url_for("sprints_bp.sprint_create"))
    if not name:
        flash("Sprint name is required.", "danger")
        return redirect(url_for("sprints_bp.sprint_create"))
    if end < start:
        flash("The end date must be on or after the start date.", "danger")
        return redirect(url_for("sprints_bp.sprint_create"))

    sprint_id = _next_sprint_id()
    db.execute(
        "INSERT INTO sprints (sprint_id, name, start_date, end_date, created_by) VALUES (%s, %s, %s, %s, %s)",
        (sprint_id, name, start, end, user["user_id"]),
    )
    flash(f"Sprint '{name}' created.", "success")
    return redirect(url_for("sprints_bp.sprint_board", sprint_id=sprint_id))


@sprints_bp.route("/backlog")
@login_required
def backlog():
    user = get_current_user()
    if not perms.can_manage_sprints(user):
        flash("Only Admins and Project Managers can manage the backlog.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))
    issues = db.query("""
        SELECT issue_id, title, issue_type, priority, status, affected_module
        FROM issues
        WHERE sprint_id IS NULL AND status <> 'Closed'
        ORDER BY priority, issue_id
    """)
    sprints = db.query("SELECT sprint_id, name FROM sprints ORDER BY start_date DESC")
    return render_template("backlog.html", issues=issues, sprints=sprints)


@sprints_bp.route("/backlog/assign", methods=["POST"])
@login_required
def assign_to_sprint():
    user = get_current_user()
    if not perms.can_manage_sprints(user):
        flash("Only Admins and Project Managers can plan sprints.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))

    sprint = db.query("SELECT sprint_id, name FROM sprints WHERE sprint_id = %s",
                      (request.form.get("sprint_id") or "",), one=True)
    issue_ids = request.form.getlist("issue_ids")
    if not sprint:
        flash("Choose a sprint.", "warning")
        return redirect(url_for("sprints_bp.backlog"))
    if not issue_ids:
        flash("Select at least one issue.", "warning")
        return redirect(url_for("sprints_bp.backlog"))

    moved = 0
    for issue_id in issue_ids:
        issue = db.query("SELECT issue_id FROM issues WHERE issue_id = %s AND sprint_id IS NULL",
                         (issue_id,), one=True)
        if issue:
            db.execute("UPDATE issues SET sprint_id = %s, updated_date = CURRENT_DATE WHERE issue_id = %s",
                       (sprint["sprint_id"], issue_id))
            log_activity(issue_id, user["user_id"], "sprint_assigned", "Sprint", None, sprint["name"])
            moved += 1
    flash(f"{moved} issue(s) added to {sprint['name']}.", "success")
    return redirect(url_for("sprints_bp.sprint_board", sprint_id=sprint["sprint_id"]))


@sprints_bp.route("/sprints/<sprint_id>/board")
@login_required
def sprint_board(sprint_id):
    user = get_current_user()
    sprint = db.query("SELECT * FROM sprints WHERE sprint_id = %s", (sprint_id,), one=True)
    if not sprint:
        flash("Sprint not found.", "danger")
        return redirect(url_for("sprints_bp.sprint_list"))

    issues = db.query("""
        SELECT i.issue_id, i.title, i.status, i.priority, i.issue_type,
               COALESCE(u.name, 'Unassigned') AS assignee_name
        FROM issues i
        LEFT JOIN users u ON u.user_id = i.assigned_to
        WHERE i.sprint_id = %s
        ORDER BY i.priority, i.issue_id
    """, (sprint_id,))

    columns = []
    for key, title, statuses in BOARD_COLUMNS:
        cards = [i for i in issues if i["status"] in statuses]
        columns.append({"key": key, "title": title, "cards": cards})

    total = len(issues)
    completed = sum(1 for i in issues if i["status"] in COMPLETED_STATUSES)
    return render_template(
        "sprint_board.html",
        sprint=sprint,
        columns=columns,
        total=total,
        completed=completed,
        pending=total - completed,
        can_manage=perms.can_manage_sprints(user),
        allowed=perms.ALLOWED_TRANSITIONS,
    )


@sprints_bp.route("/sprints/<sprint_id>/remove/<issue_id>", methods=["POST"])
@login_required
def remove_from_sprint(sprint_id, issue_id):
    user = get_current_user()
    if not perms.can_manage_sprints(user):
        flash("Only Admins and Project Managers can change sprint contents.", "danger")
        return redirect(url_for("sprints_bp.sprint_board", sprint_id=sprint_id))
    sprint = db.query("SELECT name FROM sprints WHERE sprint_id = %s", (sprint_id,), one=True)
    db.execute("UPDATE issues SET sprint_id = NULL, updated_date = CURRENT_DATE "
               "WHERE issue_id = %s AND sprint_id = %s", (issue_id, sprint_id))
    log_activity(issue_id, user["user_id"], "sprint_removed", "Sprint",
                 sprint["name"] if sprint else sprint_id, None)
    flash(f"{issue_id} removed from the sprint.", "info")
    return redirect(url_for("sprints_bp.sprint_board", sprint_id=sprint_id))
