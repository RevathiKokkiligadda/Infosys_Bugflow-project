"""
routes/reports.py – Reports page (ADMIN, PROJECT_MANAGER).
Charts: Issues by Type donut, Issues by Status bar.
Detail table with project filter, CSV export.
"""
import csv
import io
from flask import Blueprint, request, render_template, Response, jsonify
from auth import login_required, roles_required, get_current_user
from utils import int_arg
import db
import permissions as perms

reports_bp = Blueprint("reports_bp", __name__)


@reports_bp.route("/reports")
@login_required
@roles_required("ADMIN", "PROJECT_MANAGER")
def reports_page():
    user = get_current_user()
    project_filter = request.args.get("project", "")

    projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")

    where = ""
    params = ()
    if project_filter:
        where = "WHERE i.project_id = %s"
        params = (project_filter,)

    # By-type counts
    type_counts = db.query(f"""
        SELECT i.issue_type, COUNT(*) AS cnt
        FROM issues i {where}
        GROUP BY i.issue_type ORDER BY i.issue_type
    """, params)

    # By-status counts
    status_counts = db.query(f"""
        SELECT i.status, COUNT(*) AS cnt
        FROM issues i {where}
        GROUP BY i.status ORDER BY i.status
    """, params)

    # Detail table (paginated)
    page = int_arg("page", 1)
    offset = (page - 1) * 20
    issues = db.query(f"""
        SELECT i.issue_id, i.title, i.issue_type, i.priority, i.status,
               COALESCE(u.name, 'Unassigned') AS assigned_to_name,
               i.created_date
        FROM issues i
        LEFT JOIN users u ON u.user_id = i.assigned_to
        {where}
        ORDER BY i.issue_id
        LIMIT 20 OFFSET %s
    """, params + (offset,))

    count_row = db.query(f"SELECT COUNT(*) AS cnt FROM issues i {where}", params, one=True)
    total = count_row["cnt"]
    import math
    total_pages = max(1, math.ceil(total / 20))

    return render_template("reports.html",
        type_counts=type_counts,
        status_counts=status_counts,
        issues=issues,
        projects=projects,
        project_filter=project_filter,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@reports_bp.route("/reports/csv")
@login_required
@roles_required("ADMIN", "PROJECT_MANAGER")
def export_csv():
    """Download all issues (filtered by project) as a CSV file."""
    project_filter = request.args.get("project", "")
    where = ""
    params = ()
    if project_filter:
        where = "WHERE i.project_id = %s"
        params = (project_filter,)

    issues = db.query(f"""
        SELECT i.issue_id, i.title, i.issue_type, i.priority, i.severity,
               i.status, p.project_name,
               COALESCE(u.name, 'Unassigned') AS assigned_to,
               i.created_date
        FROM issues i
        LEFT JOIN projects p ON p.project_id = i.project_id
        LEFT JOIN users u ON u.user_id = i.assigned_to
        {where}
        ORDER BY i.issue_id
    """, params)

    # Build CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Issue ID", "Title", "Type", "Priority", "Severity",
                     "Status", "Project", "Assigned To", "Created Date"])
    for row in issues:
        writer.writerow([
            row["issue_id"], row["title"], row["issue_type"],
            row["priority"], row["severity"], row["status"],
            row["project_name"], row["assigned_to"],
            str(row["created_date"]) if row["created_date"] else "",
        ])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=bugflow_issues_report.csv"},
    )


@reports_bp.route("/api/reports/summary", methods=["GET"])
@login_required
def api_report_summary():
    """Issue counts by status, priority, severity and type.
    Optional ?project_id=PRJ-001 limits the counts to one project.
    Only ADMIN and PROJECT_MANAGER can use it."""
    user = get_current_user()
    if not perms.can_view_reports(user):
        return jsonify({"error": "Only Admins and Project Managers can view reports"}), 403

    project_id = request.args.get("project_id") or None
    where = "WHERE project_id = %s" if project_id else ""
    params = (project_id,) if project_id else ()

    def counts(column):
        rows = db.query(f"SELECT {column} AS k, COUNT(*) AS n FROM issues {where} "
                        f"GROUP BY {column}", params)
        return {row["k"]: row["n"] for row in rows}

    by_status = counts("status")
    total = sum(by_status.values())
    completed = by_status.get("Resolved", 0) + by_status.get("Closed", 0)
    return jsonify({
        "project_id": project_id,
        "total": total,
        "completed": completed,
        "pending": total - completed,
        "by_status": by_status,
        "by_priority": counts("priority"),
        "by_severity": counts("severity"),
        "by_type": counts("issue_type"),
    })


# ---- Project analytics (Milestone 3, Day 3) ----------------------------------

@reports_bp.route("/api/analytics/summary", methods=["GET"])
@login_required
def api_analytics_summary():
    """Totals, status counts, pending, completed, completion rate, average resolution time
    and defects by module. Optional ?project_id=PRJ-001. Admin and Project Manager only."""
    import analytics
    user = get_current_user()
    if not perms.can_view_reports(user):
        return jsonify({"error": "Only Admins and Project Managers can view analytics"}), 403
    project_id = request.args.get("project_id") or None
    if project_id and not db.query("SELECT 1 AS x FROM projects WHERE project_id = %s",
                                   (project_id,), one=True):
        return jsonify({"error": "Project not found"}), 404
    body = analytics.status_summary(project_id)
    body["resolution"] = analytics.average_resolution_days(project_id)
    body["modules"] = analytics.module_defects(project_id)
    return jsonify(body)


@reports_bp.route("/api/analytics/trend", methods=["GET"])
@login_required
def api_analytics_trend():
    """Created and resolved issues per month. Optional ?project_id= and ?months= (1 to 36)."""
    import analytics
    user = get_current_user()
    if not perms.can_view_reports(user):
        return jsonify({"error": "Only Admins and Project Managers can view analytics"}), 403
    try:
        months = int(request.args.get("months", 12))
    except ValueError:
        return jsonify({"error": "months must be a whole number"}), 400
    if not 1 <= months <= 36:
        return jsonify({"error": "months must be between 1 and 36"}), 400
    project_id = request.args.get("project_id") or None
    return jsonify({"project_id": project_id, "months": months,
                    "trend": analytics.monthly_trend(project_id, months)})


@reports_bp.route("/api/analytics/projects", methods=["GET"])
@login_required
def api_analytics_projects():
    """One row per project with total, pending and completed issues."""
    import analytics
    user = get_current_user()
    if not perms.can_view_reports(user):
        return jsonify({"error": "Only Admins and Project Managers can view analytics"}), 403
    return jsonify({"projects": analytics.project_overview()})
