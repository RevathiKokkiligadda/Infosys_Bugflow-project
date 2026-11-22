"""/admin/dashboard is kept only as a link. The Admin's dashboard is /dashboard."""
from flask import Blueprint, redirect, url_for

admin_bp = Blueprint("admin_bp", __name__)


@admin_bp.route("/admin/dashboard")
def admin_dashboard():
    return redirect(url_for("dashboard_bp.dashboard"))
