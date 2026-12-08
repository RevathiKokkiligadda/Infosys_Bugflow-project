"""
routes/database.py – Admin-only read-only database inspector.
Shows tables (Users, Projects, Issues, Workflow States) with pagination,
and a connection info card. Never shows passwords or hashes.
Uses a hardcoded whitelist for table names (no SQL injection via table name).
"""
import math
from flask import Blueprint, request, render_template
from auth import login_required, roles_required
from utils import int_arg
import db
import config

database_bp = Blueprint("database_bp", __name__)

# Hardcoded whitelist – only these tables can be viewed
TABLE_WHITELIST = {
    "users": {
        "label": "Users",
        "query": "SELECT user_id, name, email, role, department, is_active, created_at FROM users",
        "order": "ORDER BY user_id",
    },
    "projects": {
        "label": "Projects",
        "query": "SELECT * FROM projects",
        "order": "ORDER BY project_id",
    },
    "issues": {
        "label": "Issues",
        "query": """SELECT issue_id, title, issue_type, severity, priority, status,
                    project_id, assigned_to, reported_by, created_date FROM issues""",
        "order": "ORDER BY issue_id",
    },
    "workflow_states": {
        "label": "Workflow States",
        "query": "SELECT * FROM workflow_states",
        "order": "ORDER BY state_order",
    },
}

PAGE_SIZE = 20


@database_bp.route("/database")
@login_required
@roles_required("ADMIN")
def database_page():
    active_tab = request.args.get("tab", "users")
    if active_tab not in TABLE_WHITELIST:
        active_tab = "users"

    tbl = TABLE_WHITELIST[active_tab]
    page = int_arg("page", 1)
    offset = (page - 1) * PAGE_SIZE

    # Count
    count_sql = f"SELECT COUNT(*) AS cnt FROM {active_tab}"
    total = db.query(count_sql, one=True)["cnt"]
    total_pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(page, total_pages)
    offset = (page - 1) * PAGE_SIZE

    rows = db.query(f"{tbl['query']} {tbl['order']} LIMIT %s OFFSET %s", (PAGE_SIZE, offset))

    # Connection info – never show password
    db_info = {
        "db_type": "PostgreSQL",
        "db_name": config.DB_NAME,
        "username": config.DB_USER,
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "app_status": "Flask application is running on port 5000",
    }

    return render_template("database.html",
        tables=TABLE_WHITELIST,
        active_tab=active_tab,
        rows=rows,
        db_info=db_info,
        page=page,
        total_pages=total_pages,
        total=total,
    )
