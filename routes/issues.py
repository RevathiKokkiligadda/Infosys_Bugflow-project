"""
routes/issues.py – Issue CRUD, status updates, assignment, search/filter/pagination.
All permission checks are server-side via permissions.py functions.
"""
import math
from flask import (
    Blueprint, request, render_template, redirect, url_for,
    flash, jsonify, abort,
)
from auth import login_required, roles_required, get_current_user
from utils import int_arg
import db
import permissions as perms

from activity import log_activity, log_field_changes, user_name

issues_bp = Blueprint("issues_bp", __name__)

PAGE_SIZE = 20


# ---------------------------------------------------------------------------
# Helper: next issue ID = BUG-{max+1:05d}
# ---------------------------------------------------------------------------
def _next_issue_id():
    row = db.query(
        "SELECT issue_id FROM issues ORDER BY issue_id DESC LIMIT 1", one=True
    )
    if row:
        num = int(row["issue_id"].split("-")[1]) + 1
    else:
        num = 1
    return f"BUG-{num:05d}"


# ---------------------------------------------------------------------------
# Issue list (paginated, filtered, searchable)
# ---------------------------------------------------------------------------
@issues_bp.route("/issues")
@login_required
def issues_list():
    user = get_current_user()
    return _render_issues_list(user, template="issues.html")


@issues_bp.route("/api/issues")
@login_required
def api_issues_list():
    user = get_current_user()
    result = _build_issues_query(user)
    return jsonify(result)


def _render_issues_list(user, template, extra_where="", extra_params=(), title="Issues"):
    result = _build_issues_query(user, extra_where, extra_params)
    # Load projects for filter dropdown
    projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")
    return render_template(
        template,
        issues=result["issues"],
        page=result["page"],
        total_pages=result["total_pages"],
        total=result["total"],
        start_num=result["start_num"],
        end_num=result["end_num"],
        projects=projects,
        title=title,
    )


def _build_issues_query(user, extra_where="", extra_params=()):
    """Build the filtered/paginated issue query."""
    search = request.args.get("search", "").strip()
    project = request.args.get("project", "").strip()
    issue_type = request.args.get("type", "").strip()
    status = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()
    page = int_arg("page", 1)

    where_clauses = []
    params = list(extra_params)

    # Developers see only their assigned issues
    if user["role"] == "DEVELOPER":
        where_clauses.append("i.assigned_to = %s")
        params.append(user["user_id"])

    if search:
        where_clauses.append("(i.title ILIKE %s OR i.issue_id ILIKE %s)")
        params.extend([f"%{search}%", f"%{search}%"])
    if project:
        where_clauses.append("i.project_id = %s")
        params.append(project)
    if issue_type:
        where_clauses.append("i.issue_type = %s")
        params.append(issue_type)
    if status:
        where_clauses.append("i.status = %s")
        params.append(status)
    if priority:
        where_clauses.append("i.priority = %s")
        params.append(priority)

    if extra_where:
        where_clauses.append(extra_where)

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    # Count total
    count_row = db.query(
        f"SELECT COUNT(*) AS cnt FROM issues i {where_sql}",
        tuple(params), one=True,
    )
    total = count_row["cnt"]
    total_pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(page, total_pages)
    offset = (page - 1) * PAGE_SIZE

    issues = db.query(f"""
        SELECT i.issue_id, i.title, i.issue_type, i.affected_module, i.severity, i.priority,
               i.status, i.project_id, p.project_name,
               COALESCE(u.name, 'Unassigned') AS assigned_to_name,
               i.assigned_to, i.reported_by, i.created_date
        FROM issues i
        LEFT JOIN projects p ON p.project_id = i.project_id
        LEFT JOIN users u ON u.user_id = i.assigned_to
        {where_sql}
        ORDER BY i.issue_id DESC
        LIMIT %s OFFSET %s
    """, tuple(params) + (PAGE_SIZE, offset))

    return {
        "issues": issues,
        "page": page,
        "total_pages": total_pages,
        "total": total,
        "start_num": offset + 1 if total > 0 else 0,
        "end_num": min(offset + PAGE_SIZE, total),
    }


# ---------------------------------------------------------------------------
# My Issues (Developer), Reported Issues (Tester), My Tests (Tester)
# ---------------------------------------------------------------------------
@issues_bp.route("/my-issues")
@login_required
def my_issues():
    user = get_current_user()
    tab = request.args.get("tab", "all")
    extra_where = ""
    if tab == "open":
        extra_where = "i.status = 'Open'"
    elif tab == "in_progress":
        extra_where = "i.status = 'In Progress'"
    elif tab == "resolved":
        extra_where = "i.status = 'Resolved'"

    projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")

    search = request.args.get("search", "").strip()
    page_num = int_arg("page", 1)
    clauses = ["i.assigned_to = %s"]
    params = [user["user_id"]]
    if extra_where:
        clauses.append(extra_where)
    if search:
        clauses.append("(i.title ILIKE %s OR i.issue_id ILIKE %s)")
        params.extend([f"%{search}%", f"%{search}%"])

    where_sql = "WHERE " + " AND ".join(clauses)
    count_row = db.query(f"SELECT COUNT(*) AS cnt FROM issues i {where_sql}", tuple(params), one=True)
    total = count_row["cnt"]
    total_pages = max(1, math.ceil(total / PAGE_SIZE))
    page_num = min(page_num, total_pages)
    offset = (page_num - 1) * PAGE_SIZE

    issues = db.query(f"""
        SELECT i.issue_id, i.title, i.issue_type, i.affected_module, i.severity, i.priority,
               i.status, i.project_id, p.project_name,
               COALESCE(u.name, 'Unassigned') AS assigned_to_name,
               i.assigned_to, i.reported_by, i.created_date
        FROM issues i
        LEFT JOIN projects p ON p.project_id = i.project_id
        LEFT JOIN users u ON u.user_id = i.assigned_to
        {where_sql}
        ORDER BY i.issue_id DESC LIMIT %s OFFSET %s
    """, tuple(params) + (PAGE_SIZE, offset))

    return render_template("my_issues.html",
        issues=issues, page=page_num, total_pages=total_pages,
        total=total, start_num=offset+1 if total else 0,
        end_num=min(offset+PAGE_SIZE, total), projects=projects,
        tab=tab, title="My Issues",
    )


@issues_bp.route("/reported-issues")
@login_required
def reported_issues():
    user = get_current_user()
    result = _build_issues_query(user, extra_where="i.reported_by = %s", extra_params=(user["user_id"],))
    projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")
    return render_template("issues.html",
        issues=result["issues"], page=result["page"],
        total_pages=result["total_pages"], total=result["total"],
        start_num=result["start_num"], end_num=result["end_num"],
        projects=projects, title="Reported Issues",
    )


@issues_bp.route("/my-tests")
@login_required
def my_tests():
    user = get_current_user()
    result = _build_issues_query(user, extra_where="i.status = 'Testing'", extra_params=())
    projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")
    return render_template("issues.html",
        issues=result["issues"], page=result["page"],
        total_pages=result["total_pages"], total=result["total"],
        start_num=result["start_num"], end_num=result["end_num"],
        projects=projects, title="My Tests",
    )


# ---------------------------------------------------------------------------
# Issue detail
# ---------------------------------------------------------------------------
@issues_bp.route("/issues/<issue_id>")
@login_required
def issue_detail(issue_id):
    user = get_current_user()
    issue = db.query("""
        SELECT i.*, p.project_name,
               COALESCE(a.name, 'Unassigned') AS assigned_to_name,
               r.name AS reported_by_name
        FROM issues i
        LEFT JOIN projects p ON p.project_id = i.project_id
        LEFT JOIN users a ON a.user_id = i.assigned_to
        LEFT JOIN users r ON r.user_id = i.reported_by
        WHERE i.issue_id = %s
    """, (issue_id,), one=True)

    if not issue:
        if request.path.startswith("/api/"):
            return jsonify({"error": "Issue not found"}), 404
        flash("Issue not found.", "danger")
        return redirect(url_for("issues_bp.issues_list"))

    if not perms.can_view_issue(user, issue):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Access denied"}), 403
        flash("You can only view issues assigned to you.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))

    # Allowed next statuses for the dropdown
    allowed_transitions = perms.ALLOWED_TRANSITIONS.get(issue["status"], [])

    developers = db.query(
        "SELECT user_id, name FROM users WHERE role = 'DEVELOPER' AND is_active = TRUE ORDER BY name"
    )

    comments = db.query("""
        SELECT c.body, c.created_at, u.name AS author_name
        FROM comments c LEFT JOIN users u ON u.user_id = c.author_id
        WHERE c.issue_id = %s ORDER BY c.created_at, c.comment_id
    """, (issue_id,))
    attachments = db.query("""
        SELECT a.attachment_id, a.original_name, a.size_bytes, a.uploaded_at, u.name AS uploader_name
        FROM attachments a LEFT JOIN users u ON u.user_id = a.uploaded_by
        WHERE a.issue_id = %s ORDER BY a.uploaded_at, a.attachment_id
    """, (issue_id,))
    activity = db.query("""
        SELECT ia.action, ia.field_name, ia.old_value, ia.new_value, ia.created_at, u.name AS actor_name
        FROM issue_activity ia LEFT JOIN users u ON u.user_id = ia.actor_id
        WHERE ia.issue_id = %s ORDER BY ia.created_at DESC, ia.activity_id DESC
    """, (issue_id,))

    commits = db.query("""SELECT commit_sha, message, author, commit_url, committed_at
        FROM issue_commits WHERE issue_id = %s
        ORDER BY committed_at DESC NULLS LAST, commit_id DESC""", (issue_id,))

    return render_template("issue_detail.html",
        issue=issue,
        allowed_transitions=allowed_transitions,
        can_edit=perms.can_edit_issue(user, issue),
        can_delete=perms.can_delete_issue(user),
        can_assign=perms.can_assign_issue(user),
        can_change_status=len(allowed_transitions) > 0,
        developers=developers,
        comments=comments,
        attachments=attachments,
        activity=activity,
        commits=commits,
    )


@issues_bp.route("/api/issues/<issue_id>")
@login_required
def api_issue_detail(issue_id):
    user = get_current_user()
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    if not issue:
        return jsonify({"error": "Issue not found"}), 404
    if not perms.can_view_issue(user, issue):
        return jsonify({"error": "Access denied"}), 403
    return jsonify(dict(issue))


# ---------------------------------------------------------------------------
# Create issue
# ---------------------------------------------------------------------------
PRIORITIES = ["P1", "P2", "P3", "P4"]
AFFECTED_MODULES = ["Login", "Dashboard", "Issues", "Projects", "Users", "Reports", "Payment", "Other"]
ISSUE_TYPES = ["Bug", "Feature Request", "Enhancement", "Technical Debt"]

# Stored for every issue type.
COMMON_DETAIL_FIELDS = ["environment", "business_impact"]
# Stored only for the matching type. Other types have these cleared on save.
TYPE_DETAIL_FIELDS = {
    "Bug": ["steps_to_reproduce", "expected_result", "actual_result"],
    "Enhancement": ["expected_benefit", "acceptance_criteria"],
    "Technical Debt": ["debt_reason", "debt_impact"],
    "Feature Request": [],
}
# Must be filled in for the matching type.
TYPE_REQUIRED_FIELDS = {
    "Bug": ["steps_to_reproduce", "expected_result", "actual_result"],
    "Enhancement": ["expected_benefit"],
    "Technical Debt": ["debt_reason"],
    "Feature Request": ["business_impact"],
}
ALL_DETAIL_FIELDS = COMMON_DETAIL_FIELDS + sorted(
    {f for fields in TYPE_DETAIL_FIELDS.values() for f in fields}
)
FIELD_LABELS = {
    "steps_to_reproduce": "Steps to Reproduce",
    "expected_result": "Expected Result",
    "actual_result": "Actual Result",
    "expected_benefit": "Expected Benefit",
    "acceptance_criteria": "Acceptance Criteria",
    "debt_reason": "Reason for Technical Debt",
    "debt_impact": "Impact if Not Fixed",
    "business_impact": "Business Impact",
    "environment": "Environment",
}


def collect_details(source, issue_type):
    """Read the type-specific fields. Fields that belong to another type are set to NULL."""
    allowed = set(COMMON_DETAIL_FIELDS) | set(TYPE_DETAIL_FIELDS.get(issue_type, []))
    details = {}
    for field in ALL_DETAIL_FIELDS:
        value = str(source.get(field) or "").strip() if field in allowed else ""
        details[field] = value or None
    return details


def missing_fields(issue_type, details):
    """Return the labels of required fields that are empty for this issue type."""
    return [FIELD_LABELS[f] for f in TYPE_REQUIRED_FIELDS.get(issue_type, []) if not details.get(f)]


@issues_bp.route("/issues/create", methods=["GET", "POST"])
@login_required
def create_issue():
    user = get_current_user()
    if not perms.can_create_issue(user):
        flash("You do not have permission to create issues.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))

    if request.method == "GET":
        projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")
        developers = db.query(
            "SELECT user_id, name FROM users WHERE role = 'DEVELOPER' AND is_active = TRUE ORDER BY name"
        )
        return render_template("create_issue.html", projects=projects, developers=developers,
                               affected_modules=AFFECTED_MODULES)

    # POST
    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    issue_type = request.form.get("issue_type", "Bug")
    severity = request.form.get("severity", "Medium")
    priority = request.form.get("priority", "P2")
    if priority not in PRIORITIES:
        priority = "P2"
    affected_module = (request.form.get("affected_module") or "").strip() or None
    project_id = request.form.get("project_id") or None
    assigned_to = request.form.get("assigned_to") or None

    if not title or not description:
        flash("Title and description are required.", "danger")
        return redirect(url_for("issues_bp.create_issue"))

    if issue_type not in ISSUE_TYPES:
        issue_type = "Bug"
    details = collect_details(request.form, issue_type)
    missing = missing_fields(issue_type, details)
    if missing:
        flash("Please fill in: " + ", ".join(missing) + ".", "danger")
        return redirect(url_for("issues_bp.create_issue"))

    issue_id = _next_issue_id()
    values = {
        "issue_id": issue_id, "title": title, "description": description,
        "issue_type": issue_type, "severity": severity, "priority": priority,
        "status": "Open", "project_id": project_id, "reported_by": user["user_id"],
        "assigned_to": assigned_to, "affected_module": affected_module, **details,
    }
    columns = ", ".join(values)
    placeholders = ", ".join(["%s"] * len(values))
    db.execute(f"INSERT INTO issues ({columns}, created_date) VALUES ({placeholders}, CURRENT_DATE)",
               tuple(values.values()))

    log_activity(issue_id, user["user_id"], "created", None, None, title)
    flash(f"Issue {issue_id} created successfully!", "success")
    return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))


@issues_bp.route("/api/issues", methods=["POST"])
@login_required
def api_create_issue():
    user = get_current_user()
    if not perms.can_create_issue(user):
        return jsonify({"error": "You do not have permission to create issues"}), 403

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        return jsonify({"error": "Title and description are required"}), 400
    if len(title) > 200:
        return jsonify({"error": "Title must be 200 characters or fewer"}), 400

    issue_type = data.get("issue_type", "Bug")
    if issue_type not in ISSUE_TYPES:
        return jsonify({"error": f"issue_type must be one of {ISSUE_TYPES}"}), 400
    details = collect_details(data, issue_type)
    missing = missing_fields(issue_type, details)
    if missing:
        return jsonify({"error": "Missing required fields", "fields": missing}), 400

    issue_id = _next_issue_id()
    values = {
        "issue_id": issue_id, "title": title, "description": description,
        "issue_type": issue_type, "severity": data.get("severity", "Medium"),
        "priority": data.get("priority", "P2"), "status": "Open",
        "project_id": data.get("project_id"), "reported_by": user["user_id"],
        "assigned_to": data.get("assigned_to"), **details,
    }
    columns = ", ".join(values)
    placeholders = ", ".join(["%s"] * len(values))
    db.execute(f"INSERT INTO issues ({columns}, created_date) VALUES ({placeholders}, CURRENT_DATE)",
               tuple(values.values()))
    log_activity(issue_id, user["user_id"], "created", None, None, title)
    return jsonify({"message": "Issue created", "issue_id": issue_id}), 201


# ---------------------------------------------------------------------------
# Edit issue
# ---------------------------------------------------------------------------
@issues_bp.route("/issues/<issue_id>/edit", methods=["GET", "POST"])
@login_required
def edit_issue(issue_id):
    user = get_current_user()
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    if not issue:
        flash("Issue not found.", "danger")
        return redirect(url_for("issues_bp.issues_list"))

    if not perms.can_edit_issue(user, issue):
        flash("You do not have permission to edit this issue.", "danger")
        return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))

    if request.method == "GET":
        projects = db.query("SELECT project_id, project_name FROM projects ORDER BY project_name")
        developers = db.query(
            "SELECT user_id, name FROM users WHERE role = 'DEVELOPER' AND is_active = TRUE ORDER BY name"
        )
        return render_template("edit_issue.html", issue=issue, projects=projects, developers=developers,
                               affected_modules=AFFECTED_MODULES)

    # POST – update fields (NOT status; status has its own endpoint)
    issue_type = request.form.get("issue_type", issue["issue_type"])
    if issue_type not in ISSUE_TYPES:
        issue_type = issue["issue_type"]
    details = collect_details(request.form, issue_type)
    missing = missing_fields(issue_type, details)
    if missing:
        flash("Please fill in: " + ", ".join(missing) + ".", "danger")
        return redirect(url_for("issues_bp.edit_issue", issue_id=issue_id))

    updates = {
        "title": request.form.get("title", issue["title"]),
        "description": request.form.get("description", issue["description"]),
        "issue_type": issue_type,
        "severity": request.form.get("severity", issue["severity"]),
        "priority": request.form.get("priority", issue["priority"]),
        "project_id": request.form.get("project_id") or issue["project_id"],
        "component": request.form.get("component") or issue.get("component"),
        "affected_module": request.form.get("affected_module") or issue.get("affected_module"),
        **details,
    }
    assignments = ", ".join(f"{column} = %s" for column in updates)
    db.execute(f"UPDATE issues SET {assignments}, updated_date = CURRENT_DATE WHERE issue_id = %s",
               (*updates.values(), issue_id))
    log_field_changes(issue_id, user["user_id"], issue, updates)
    flash(f"Issue {issue_id} updated.", "success")
    return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))


@issues_bp.route("/api/issues/<issue_id>", methods=["PUT"])
@login_required
def api_edit_issue(issue_id):
    user = get_current_user()
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    if not issue:
        return jsonify({"error": "Issue not found"}), 404
    if not perms.can_edit_issue(user, issue):
        return jsonify({"error": "You do not have permission to edit this issue"}), 403

    data = request.get_json(silent=True) or {}
    if len(str(data.get("title", ""))) > 200:
        return jsonify({"error": "Title must be 200 characters or fewer"}), 400
    merged = {field: issue.get(field) for field in ALL_DETAIL_FIELDS}
    merged.update(data)
    issue_type = data.get("issue_type", issue["issue_type"])
    if issue_type not in ISSUE_TYPES:
        return jsonify({"error": f"issue_type must be one of {ISSUE_TYPES}"}), 400
    details = collect_details(merged, issue_type)
    missing = missing_fields(issue_type, details)
    if missing:
        return jsonify({"error": "Missing required fields", "fields": missing}), 400

    updates = {
        "title": data.get("title", issue["title"]),
        "description": data.get("description", issue["description"]),
        "issue_type": issue_type,
        "severity": data.get("severity", issue["severity"]),
        "priority": data.get("priority", issue["priority"]),
        "project_id": data.get("project_id", issue["project_id"]),
        **details,
    }
    assignments = ", ".join(f"{column} = %s" for column in updates)
    db.execute(f"UPDATE issues SET {assignments}, updated_date = CURRENT_DATE WHERE issue_id = %s",
               (*updates.values(), issue_id))
    log_field_changes(issue_id, user["user_id"], issue, updates)
    return jsonify({"message": f"Issue {issue_id} updated"})


# ---------------------------------------------------------------------------
# Delete issue
# ---------------------------------------------------------------------------
@issues_bp.route("/issues/<issue_id>/delete", methods=["POST"])
@login_required
def delete_issue(issue_id):
    user = get_current_user()
    if not perms.can_delete_issue(user):
        flash("You do not have permission to delete issues.", "danger")
        return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))

    db.execute("DELETE FROM issues WHERE issue_id = %s", (issue_id,))
    flash(f"Issue {issue_id} deleted.", "info")
    return redirect(url_for("issues_bp.issues_list"))


@issues_bp.route("/api/issues/<issue_id>", methods=["DELETE"])
@login_required
def api_delete_issue(issue_id):
    user = get_current_user()
    if not perms.can_delete_issue(user):
        return jsonify({"error": "Only ADMIN or PROJECT_MANAGER can delete issues"}), 403
    deleted = db.execute("DELETE FROM issues WHERE issue_id = %s", (issue_id,))
    if deleted == 0:
        return jsonify({"error": "Issue not found"}), 404
    return jsonify({"message": f"Issue {issue_id} deleted"})


# ---------------------------------------------------------------------------
# Status update (workflow transitions)
# ---------------------------------------------------------------------------
def _change_status(user, issue, new_status):
    """Validate and apply one status change. Returns (ok, message).

    Automatic actions run here so every entry point (form or API) behaves the same:
      * moving to Resolved stamps resolution_date
      * moving to Closed stamps closed_date
      * a tester sending an issue back (Testing -> In Progress) adds a rework note to the history
    """
    allowed, reason = perms.can_change_status(user, issue, new_status)
    if not allowed:
        return False, reason

    issue_id = issue["issue_id"]
    old_status = issue["status"]
    updates = ["status = %s", "updated_date = CURRENT_DATE"]
    params = [new_status]
    if new_status == "Resolved":
        updates.append("resolution_date = CURRENT_DATE")
    if new_status == "Closed":
        updates.append("closed_date = CURRENT_DATE")

    db.execute(f"UPDATE issues SET {', '.join(updates)} WHERE issue_id = %s", (*params, issue_id))
    log_activity(issue_id, user["user_id"], "status_changed", "Status", old_status, new_status)
    if old_status == "Testing" and new_status == "In Progress":
        log_activity(issue_id, user["user_id"], "automation", "Rework",
                     None, "Sent back to In Progress for rework")
    return True, f"Status updated to '{new_status}'."


@issues_bp.route("/issues/<issue_id>/status", methods=["POST"])
@login_required
def update_status(issue_id):
    user = get_current_user()
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    if not issue:
        flash("Issue not found.", "danger")
        return redirect(url_for("issues_bp.issues_list"))

    # Board pages send return_to so the user comes back to the board. Only allow sprint pages.
    return_to = request.form.get("return_to", "")
    target = return_to if return_to.startswith("/sprints/") else url_for("issues_bp.issue_detail", issue_id=issue_id)

    ok, message = _change_status(user, issue, (request.form.get("status") or "").strip())
    flash(message, "success" if ok else "danger")
    return redirect(target)


@issues_bp.route("/api/issues/<issue_id>/status", methods=["POST"])
@login_required
def api_update_status(issue_id):
    user = get_current_user()
    issue = db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    if not issue:
        return jsonify({"error": "Issue not found"}), 404

    if not perms.can_view_issue(user, issue):
        return jsonify({"error": "You do not have access to this issue"}), 403

    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    if not new_status:
        return jsonify({"error": "New status is required"}), 400

    ok, message = _change_status(user, issue, new_status)
    if not ok:
        return jsonify({"error": message}), 400
    return jsonify({"message": message})


# ---------------------------------------------------------------------------
# Assign issue
# ---------------------------------------------------------------------------
@issues_bp.route("/issues/<issue_id>/assign", methods=["POST"])
@login_required
def assign_issue(issue_id):
    user = get_current_user()
    if not perms.can_assign_issue(user):
        flash("You do not have permission to assign issues.", "danger")
        return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))

    assigned_to = request.form.get("assigned_to") or None
    current = db.query("SELECT assigned_to FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    old_id = current["assigned_to"] if current else None
    db.execute("UPDATE issues SET assigned_to = %s, updated_date = CURRENT_DATE WHERE issue_id = %s",
               (assigned_to, issue_id))
    log_activity(issue_id, user["user_id"], "assigned", "Assignee",
                 user_name(old_id), user_name(assigned_to))
    flash("Issue assigned successfully.", "success")
    return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id))


@issues_bp.route("/api/issues/<issue_id>/assign", methods=["POST"])
@login_required
def api_assign_issue(issue_id):
    user = get_current_user()
    if not perms.can_assign_issue(user):
        return jsonify({"error": "Only ADMIN or PROJECT_MANAGER can assign issues"}), 403

    data = request.get_json(silent=True) or {}
    assigned_to = data.get("assigned_to")
    if assigned_to is not None:
        assignee = db.query("SELECT role FROM users WHERE user_id = %s", (assigned_to,), one=True)
        if not assignee or assignee["role"] != "DEVELOPER":
            return jsonify({"error": "Issues can only be assigned to DEVELOPER users"}), 400
    current = db.query("SELECT assigned_to FROM issues WHERE issue_id = %s", (issue_id,), one=True)
    old_id = current["assigned_to"] if current else None
    db.execute("UPDATE issues SET assigned_to = %s, updated_date = CURRENT_DATE WHERE issue_id = %s",
               (assigned_to, issue_id))
    log_activity(issue_id, user["user_id"], "assigned", "Assignee",
                 user_name(old_id), user_name(assigned_to))
    return jsonify({"message": "Issue assigned successfully"})
