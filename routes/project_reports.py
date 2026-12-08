"""Project reports, productivity and CSV exports for Admins and Project Managers (Milestone 4, Day 5)."""
import csv
import io

from flask import Blueprint, Response, flash, redirect, render_template, url_for

import analytics
import permissions as perms
from auth import get_current_user, login_required

project_reports_bp = Blueprint("project_reports_bp", __name__)


def _allowed():
    user = get_current_user()
    if perms.can_view_reports(user):
        return True
    flash("Only Admins and Project Managers can view reports.", "danger")
    return False


@project_reports_bp.route("/reports/project")
@login_required
def project_report_page():
    if not _allowed():
        return redirect(url_for("dashboard_bp.dashboard"))
    return render_template("project_reports.html",
                           projects=analytics.project_report(),
                           productivity=analytics.monthly_productivity(12),
                           fix=analytics.bug_fix_rate(None),
                           resolution=analytics.average_resolution_days(None),
                           summary=analytics.status_summary(None))


PROJECT_FIELDS = ["project_id", "project_name", "total", "open", "in_progress", "completed",
                  "bugs", "bugs_fixed", "fix_rate_pct", "avg_resolution_days"]
PRODUCTIVITY_FIELDS = ["month", "name", "role", "resolved"]


def _csv(rows, filename, fieldnames):
    """CSV with a header row, even when there are no rows."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@project_reports_bp.route("/reports/project.csv")
@login_required
def project_report_csv():
    if not _allowed():
        return redirect(url_for("dashboard_bp.dashboard"))
    return _csv(analytics.project_report(), "project_report.csv", PROJECT_FIELDS)


@project_reports_bp.route("/reports/productivity.csv")
@login_required
def productivity_csv():
    if not _allowed():
        return redirect(url_for("dashboard_bp.dashboard"))
    return _csv(analytics.monthly_productivity(12), "monthly_productivity.csv", PRODUCTIVITY_FIELDS)
