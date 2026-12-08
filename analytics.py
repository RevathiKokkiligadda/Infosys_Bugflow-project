"""Project analytics (Milestone 3, Day 3).

Every number is calculated from the issues table, so the figures always match the stored data.
"""
import db

OPEN_STATUSES = ("Open", "In Progress", "Testing")
COMPLETED_STATUSES = ("Resolved", "Closed")


def _scope(project_id):
    """SQL filter for one project, or for all projects when project_id is None."""
    if project_id:
        return "WHERE project_id = %s", (project_id,)
    return "", ()


def status_summary(project_id=None):
    """Totals, status counts, pending and completed issues, and the completion rate."""
    where, params = _scope(project_id)
    rows = db.query(f"SELECT status, COUNT(*) AS n FROM issues {where} GROUP BY status", params)
    by_status = {r["status"]: r["n"] for r in rows}
    for status in ("Open", "In Progress", "Testing", "Resolved", "Closed"):
        by_status.setdefault(status, 0)

    total = sum(by_status.values())
    completed = sum(by_status[s] for s in COMPLETED_STATUSES)
    pending = sum(by_status[s] for s in OPEN_STATUSES)
    return {
        "project_id": project_id,
        "total": total,
        "open": by_status["Open"],
        "in_progress": by_status["In Progress"],
        "testing": by_status["Testing"],
        "resolved": by_status["Resolved"],
        "closed": by_status["Closed"],
        "pending": pending,
        "completed": completed,
        "completion_rate": round(100.0 * completed / total, 1) if total else 0.0,
    }


def average_resolution_days(project_id=None):
    """Average days from creation to resolution, over issues that have been resolved."""
    where, params = _scope(project_id)
    and_clause = "AND" if where else "WHERE"
    row = db.query(
        f"""SELECT AVG(resolution_date - created_date) AS avg_days, COUNT(*) AS n
            FROM issues {where} {and_clause} resolution_date IS NOT NULL AND created_date IS NOT NULL""",
        params, one=True)
    avg = row["avg_days"]
    return {"average_days": round(float(avg), 1) if avg is not None else None,
            "resolved_issues_measured": row["n"]}


def module_defects(project_id=None):
    """Defects per affected module, with each module's share of all defects (defect density)."""
    where, params = _scope(project_id)
    rows = db.query(
        f"""SELECT COALESCE(affected_module, 'Not set') AS module, COUNT(*) AS n
            FROM issues {where} GROUP BY COALESCE(affected_module, 'Not set')
            ORDER BY n DESC, module""", params)
    total = sum(r["n"] for r in rows)
    return [{"module": r["module"], "defects": r["n"],
             "share_pct": round(100.0 * r["n"] / total, 1) if total else 0.0} for r in rows]


def monthly_trend(project_id=None, months=12):
    """Issues created and resolved per month, for the last N months (oldest first)."""
    where, params = _scope(project_id)
    and_clause = "AND" if where else "WHERE"
    created = db.query(
        f"""SELECT TO_CHAR(created_date, 'YYYY-MM') AS month, COUNT(*) AS n FROM issues {where}
            {and_clause} created_date >= (CURRENT_DATE - (%s * INTERVAL '1 month'))
            GROUP BY 1""", params + (months,))
    resolved = db.query(
        f"""SELECT TO_CHAR(resolution_date, 'YYYY-MM') AS month, COUNT(*) AS n FROM issues {where}
            {and_clause} resolution_date >= (CURRENT_DATE - (%s * INTERVAL '1 month'))
            GROUP BY 1""", params + (months,))
    c = {r["month"]: r["n"] for r in created}
    r_ = {r["month"]: r["n"] for r in resolved}
    keys = sorted(set(c) | set(r_))
    return [{"month": k, "created": c.get(k, 0), "resolved": r_.get(k, 0)} for k in keys]


def project_overview():
    """One row per project: total, pending and completed issues."""
    rows = db.query("""
        SELECT p.project_id, p.project_name,
               COUNT(i.issue_id) AS total,
               COUNT(i.issue_id) FILTER (WHERE i.status IN ('Open','In Progress','Testing')) AS pending,
               COUNT(i.issue_id) FILTER (WHERE i.status IN ('Resolved','Closed')) AS completed
        FROM projects p LEFT JOIN issues i ON i.project_id = p.project_id
        GROUP BY p.project_id, p.project_name
        ORDER BY p.project_name""")
    return [dict(r) for r in rows]


def severity_counts(project_id=None):
    """Issues per severity, from Critical to Low, in a fixed order for charts."""
    where, params = _scope(project_id)
    rows = db.query(f"""SELECT COALESCE(severity, 'Not set') AS severity, COUNT(*) AS n
                        FROM issues {where} GROUP BY COALESCE(severity, 'Not set')""", params)
    counts = {r["severity"]: r["n"] for r in rows}
    order = ["Critical", "High", "Medium", "Low", "Not set"]
    return [{"severity": level, "count": counts.get(level, 0)} for level in order]


def _describe(row):
    """Readable sentence for one history row."""
    action = row["action"]
    if action == "created":
        return "created the issue"
    if action == "commented":
        return "added a comment"
    if action == "attachment_added":
        return f"attached {row['new_value']}"
    if action == "status_changed":
        return f"changed status from {row['old_value']} to {row['new_value']}"
    if action == "assigned":
        return f"assigned to {row['new_value']}"
    if action == "sprint_assigned":
        return f"added to sprint {row['new_value']}"
    if action == "sprint_removed":
        return f"removed from sprint {row['old_value']}"
    if action == "automation":
        return "automatic: " + (row["new_value"] or "")
    return f"changed {row['field_name']}"


def recent_activity(project_id=None, limit=6):
    """The latest history entries, newest first, for the dashboard."""
    where, params = ("WHERE i.project_id = %s", (project_id,)) if project_id else ("", ())
    rows = db.query(f"""
        SELECT ia.issue_id, ia.action, ia.field_name, ia.old_value, ia.new_value, ia.created_at,
               COALESCE(u.name, 'System') AS actor
        FROM issue_activity ia
        JOIN issues i ON i.issue_id = ia.issue_id
        LEFT JOIN users u ON u.user_id = ia.actor_id
        {where}
        ORDER BY ia.created_at DESC, ia.activity_id DESC
        LIMIT %s""", params + (limit,))
    return [{
        "issue_id": r["issue_id"],
        "actor": r["actor"],
        "text": _describe(r),
        "when": r["created_at"].strftime("%d %b %Y, %I:%M %p") if r["created_at"] else "",
    } for r in rows]


def dashboard_data(project_id=None):
    """Everything the Admin dashboard shows, for one project or for all projects."""
    where, params = _scope(project_id)
    and_clause = "AND" if where else "WHERE"
    open_row = db.query(
        f"""SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE assigned_to IS NOT NULL) AS assigned
            FROM issues {where} {and_clause} status IN ('Open', 'In Progress', 'Testing')""",
        params, one=True)
    assigned_pct = (round(100.0 * open_row["assigned"] / open_row["total"], 1)
                    if open_row["total"] else 0.0)
    return {
        "summary": status_summary(project_id),
        "resolution": average_resolution_days(project_id),
        "severity": severity_counts(project_id),
        "trend": monthly_trend(project_id, 12),
        "modules": module_defects(project_id)[:5],
        "activity": recent_activity(project_id),
        "assigned_pct": assigned_pct,
        "projects": db.query("SELECT project_id, project_name FROM projects ORDER BY project_name"),
        "selected_project": project_id,
    }


def monthly_productivity(months=12):
    """Issues each developer or tester resolved per month (by resolution date), for the last N months."""
    rows = db.query("""
        SELECT u.name, u.role, TO_CHAR(i.resolution_date, 'YYYY-MM') AS month, COUNT(*) AS resolved
        FROM issues i JOIN users u ON u.user_id = i.assigned_to
        WHERE i.resolution_date IS NOT NULL
          AND i.resolution_date >= (CURRENT_DATE - (%s * INTERVAL '1 month'))
        GROUP BY u.name, u.role, TO_CHAR(i.resolution_date, 'YYYY-MM')
        ORDER BY month, u.name""", (months,))
    return [dict(r) for r in rows]


def bug_fix_rate(project_id=None):
    """Share of bug reports that are resolved or closed, overall and per project."""
    where, params = _scope(project_id)
    and_clause = "AND" if where else "WHERE"
    row = db.query(f"""SELECT COUNT(*) AS bugs,
                              COUNT(*) FILTER (WHERE status IN ('Resolved','Closed')) AS fixed
                       FROM issues {where} {and_clause} issue_type = 'Bug'""", params, one=True)
    bugs, fixed = row["bugs"], row["fixed"]
    return {"bugs": bugs, "fixed": fixed,
            "fix_rate_pct": round(100.0 * fixed / bugs, 1) if bugs else 0.0}


def project_report():
    """One row per project: totals, fix rate, and average resolution time in days."""
    rows = db.query("""
        SELECT p.project_id, p.project_name,
               COUNT(i.issue_id) AS total,
               COUNT(i.issue_id) FILTER (WHERE i.status = 'Open') AS open,
               COUNT(i.issue_id) FILTER (WHERE i.status IN ('In Progress','Testing')) AS in_progress,
               COUNT(i.issue_id) FILTER (WHERE i.status IN ('Resolved','Closed')) AS completed,
               COUNT(i.issue_id) FILTER (WHERE i.issue_type = 'Bug') AS bugs,
               COUNT(i.issue_id) FILTER (WHERE i.issue_type = 'Bug'
                                         AND i.status IN ('Resolved','Closed')) AS bugs_fixed,
               ROUND(AVG(i.resolution_date - i.created_date)::numeric, 1) AS avg_resolution_days
        FROM projects p LEFT JOIN issues i ON i.project_id = p.project_id
        GROUP BY p.project_id, p.project_name
        ORDER BY p.project_name""")
    out = []
    for r in rows:
        d = dict(r)
        d["fix_rate_pct"] = round(100.0 * d["bugs_fixed"] / d["bugs"], 1) if d["bugs"] else 0.0
        out.append(d)
    return out
