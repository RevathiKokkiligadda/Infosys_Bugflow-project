"""Settings page for Admins: read-only view of the system configuration (Milestone 4, Day 4).

Passwords and secrets are never shown. Only whether a secret is set is displayed.
"""
import os

from flask import Blueprint, render_template

import config
import db
from auth import login_required, roles_required

settings_bp = Blueprint("settings_bp", __name__)


@settings_bp.route("/settings")
@login_required
@roles_required("ADMIN")
def settings():
    totals = db.query("""SELECT (SELECT COUNT(*) FROM users) AS users,
                                (SELECT COUNT(*) FROM projects) AS projects,
                                (SELECT COUNT(*) FROM issues) AS issues""", one=True)
    rows = [
        ("Database name", getattr(config, "DB_NAME", "BugFlow")),
        ("Database server", f"{getattr(config, 'DB_HOST', '127.0.0.1')}:{getattr(config, 'DB_PORT', '5432')}"),
        ("Database user", getattr(config, "DB_USER", "postgres")),
        ("Database connections in use at most", str(db.MAX_CONNECTIONS)),
        ("Login session length", f"{getattr(config, 'JWT_EXP_HOURS', 8)} hours"),
        ("Token secret (JWT_SECRET)", "Set in .env" if os.getenv("JWT_SECRET") else
         "Not set in .env: a temporary value is used and users must log in again after a restart"),
        ("Upload size limit", "5 MB per file"),
        ("Allowed attachment types", "png, jpg, jpeg, gif, pdf, txt, log, csv"),
    ]
    return render_template("settings.html", rows=rows, totals=totals)
