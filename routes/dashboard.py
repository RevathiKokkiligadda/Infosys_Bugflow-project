"""
routes/dashboard.py – Role-specific dashboards (PRD section 7).
"""
from flask import Blueprint, render_template, jsonify, request
from auth import login_required, get_current_user
import db
import analytics

dashboard_bp = Blueprint("dashboard_bp", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    user = get_current_user()
    role = user["role"]

    if role == "ADMIN":
        data = _admin_dashboard()
        data.update(_admin_chart_data())
    elif role == "PROJECT_MANAGER":
        data = _pm_dashboard(user["user_id"])
    elif role == "DEVELOPER":
        data = _dev_dashboard(user["user_id"])
    else:
        data = _tester_dashboard(user["user_id"])

    data["role"] = role
    return render_template("dashboard.html", **data)


def _admin_chart_data():
    """Data for the charts shown below the Admin dashboard."""
    severity = analytics.severity_counts(None)
    trend = analytics.monthly_trend(None, 12)
    modules = analytics.module_defects(None)[:6]
    return {
        "severity_labels": [s["severity"] for s in severity],
        "severity_values": [s["count"] for s in severity],
        "trend_labels": [t["month"] for t in trend],
        "trend_created": [t["created"] for t in trend],
        "trend_resolved": [t["resolved"] for t in trend],
        "module_labels": [m["module"] for m in modules],
        "module_values": [m["defects"] for m in modules],
    }


@dashboard_bp.route("/api/dashboard")
@login_required
def api_dashboard():
    user = get_current_user()
    role = user["role"]
    if role == "ADMIN":
        data = _admin_dashboard()
    elif role == "PROJECT_MANAGER":
        data = _pm_dashboard(user["user_id"])
    elif role == "DEVELOPER":
        data = _dev_dashboard(user["user_id"])
    else:
        data = _tester_dashboard(user["user_id"])
    data["role"] = role
    # Convert RealDictRows to plain dicts for JSON
    for k, v in data.items():
        if isinstance(v, list):
            data[k] = [dict(r) if hasattr(r, "keys") else r for r in v]
    return jsonify(data)


def _status_counts(where="", params=()):
    """Return a dict of status counts given an optional WHERE clause."""
    sql = f"""
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status='Open') AS open,
            COUNT(*) FILTER (WHERE status='In Progress') AS in_progress,
            COUNT(*) FILTER (WHERE status='Testing') AS testing,
            COUNT(*) FILTER (WHERE status='Resolved') AS resolved,
            COUNT(*) FILTER (WHERE status='Closed') AS closed
        FROM issues {where}
    """
    return db.query(sql, params, one=True)


def _admin_dashboard():
    counts = _status_counts()
    total_users = db.query("SELECT COUNT(*) AS cnt FROM users", one=True)["cnt"]
    total_projects = db.query("SELECT COUNT(*) AS cnt FROM projects", one=True)["cnt"]

    recent_issues = db.query("""
        SELECT i.issue_id, i.title, i.issue_type, i.status, i.priority
        FROM issues i ORDER BY i.created_date DESC, i.issue_id DESC LIMIT 10
    """)
    recent_users = db.query("""
        SELECT name, email, role FROM users ORDER BY created_at DESC LIMIT 5
    """)
    return {
        "total_users": total_users,
        "total_projects": total_projects,
        **counts,
        "recent_issues": recent_issues,
        "recent_users": recent_users,
    }


def _pm_dashboard(user_id):
    # Projects managed by this PM
    my_projects = db.query(
        "SELECT project_id, project_name FROM projects WHERE project_manager = %s",
        (user_id,),
    )
    project_ids = [p["project_id"] for p in my_projects]

    if project_ids:
        placeholders = ",".join(["%s"] * len(project_ids))
        counts = _status_counts(f"WHERE project_id IN ({placeholders})", tuple(project_ids))
        # Per-project breakdown
        project_overview = db.query(f"""
            SELECT p.project_name,
                   COUNT(i.issue_id) AS total_issues,
                   COUNT(*) FILTER (WHERE i.status='Open') AS open_count,
                   COUNT(*) FILTER (WHERE i.status='In Progress') AS in_progress_count
            FROM projects p
            LEFT JOIN issues i ON i.project_id = p.project_id
            WHERE p.project_id IN ({placeholders})
            GROUP BY p.project_name
        """, tuple(project_ids))
    else:
        counts = {"total": 0, "open": 0, "in_progress": 0, "testing": 0, "resolved": 0, "closed": 0}
        project_overview = []

    return {
        "my_projects_count": len(my_projects),
        **counts,
        "project_overview": project_overview,
    }


def _dev_dashboard(user_id):
    counts = _status_counts("WHERE assigned_to = %s", (user_id,))
    my_issues = db.query("""
        SELECT issue_id, title, priority, status
        FROM issues WHERE assigned_to = %s
        ORDER BY created_date DESC LIMIT 10
    """, (user_id,))
    return {**counts, "my_issues": my_issues}


def _tester_dashboard(user_id):
    counts = _status_counts("WHERE reported_by = %s", (user_id,))
    recent_reported = db.query("""
        SELECT issue_id, title, severity, status
        FROM issues WHERE reported_by = %s
        ORDER BY created_date DESC LIMIT 10
    """, (user_id,))
    return {**counts, "recent_reported": recent_reported}
