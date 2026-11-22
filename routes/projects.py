"""
routes/projects.py – Projects list, create, edit.
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, jsonify
from auth import login_required, get_current_user
import db
import permissions as perms

projects_bp = Blueprint("projects_bp", __name__)


@projects_bp.route("/projects")
@login_required
def projects_list():
    projects = db.query("""
        SELECT p.*, u.name AS manager_name
        FROM projects p
        LEFT JOIN users u ON u.user_id = p.project_manager
        ORDER BY p.project_id
    """)
    user = get_current_user()
    return render_template("projects.html",
        projects=projects,
        can_manage=perms.can_manage_projects(user),
    )


@projects_bp.route("/projects/create", methods=["GET", "POST"])
@login_required
def create_project():
    user = get_current_user()
    if not perms.can_manage_projects(user):
        flash("You do not have permission to create projects.", "danger")
        return redirect(url_for("projects_bp.projects_list"))

    if request.method == "GET":
        managers = db.query(
            "SELECT user_id, name FROM users WHERE role IN ('ADMIN','PROJECT_MANAGER') AND is_active = TRUE ORDER BY name"
        )
        return render_template("create_project.html", managers=managers)

    # POST
    name = (request.form.get("project_name") or "").strip()
    description = (request.form.get("description") or "").strip()
    manager = request.form.get("project_manager") or None

    if not name:
        flash("Project name is required.", "danger")
        return redirect(url_for("projects_bp.create_project"))

    # Generate next ID
    row = db.query("SELECT project_id FROM projects ORDER BY project_id DESC LIMIT 1", one=True)
    num = int(row["project_id"].split("-")[1]) + 1 if row else 1
    pid = f"PRJ-{num:03d}"

    db.execute("""
        INSERT INTO projects (project_id, project_name, description, project_manager, start_date, status)
        VALUES (%s, %s, %s, %s, CURRENT_DATE, 'Active')
    """, (pid, name, description, manager))

    flash(f"Project {pid} created!", "success")
    return redirect(url_for("projects_bp.projects_list"))


@projects_bp.route("/projects/<project_id>/edit", methods=["GET", "POST"])
@login_required
def edit_project(project_id):
    user = get_current_user()
    if not perms.can_manage_projects(user):
        flash("You do not have permission to edit projects.", "danger")
        return redirect(url_for("projects_bp.projects_list"))

    project = db.query("SELECT * FROM projects WHERE project_id = %s", (project_id,), one=True)
    if not project:
        flash("Project not found.", "danger")
        return redirect(url_for("projects_bp.projects_list"))

    if request.method == "GET":
        managers = db.query(
            "SELECT user_id, name FROM users WHERE role IN ('ADMIN','PROJECT_MANAGER') AND is_active = TRUE ORDER BY name"
        )
        return render_template("edit_project.html", project=project, managers=managers)

    db.execute("""
        UPDATE projects SET project_name = %s, description = %s, project_manager = %s, status = %s
        WHERE project_id = %s
    """, (
        request.form.get("project_name", project["project_name"]),
        request.form.get("description", project["description"]),
        request.form.get("project_manager") or project["project_manager"],
        request.form.get("status", project["status"]),
        project_id,
    ))
    flash(f"Project {project_id} updated.", "success")
    return redirect(url_for("projects_bp.projects_list"))


@projects_bp.route("/api/projects/<project_id>/issues", methods=["GET"])
@login_required
def api_project_issues(project_id):
    """All issues of one project. Developers see only the issues assigned to them."""
    user = get_current_user()
    project = db.query("SELECT project_id, project_name FROM projects WHERE project_id = %s",
                       (project_id,), one=True)
    if not project:
        return jsonify({"error": "Project not found"}), 404

    sql = """SELECT i.issue_id, i.title, i.status, i.priority, i.severity, i.issue_type,
                    COALESCE(u.name, 'Unassigned') AS assignee_name
             FROM issues i LEFT JOIN users u ON u.user_id = i.assigned_to
             WHERE i.project_id = %s"""
    params = [project_id]
    if user["role"] == "DEVELOPER":
        sql += " AND i.assigned_to = %s"
        params.append(user["user_id"])
    sql += " ORDER BY i.priority, i.issue_id"
    issues = db.query(sql, tuple(params))
    return jsonify({
        "project_id": project["project_id"],
        "project_name": project["project_name"],
        "count": len(issues),
        "issues": issues,
    })
