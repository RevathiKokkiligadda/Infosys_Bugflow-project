"""
permissions.py – Server-side permission matrix and workflow transition rules.
Every permission check the app needs is a plain function here.
"""

# ---------------------------------------------------------------------------
# Allowed status transitions (from PRD section 6)
# ---------------------------------------------------------------------------
ALLOWED_TRANSITIONS = {
    "Open":        ["In Progress"],
    "In Progress": ["Testing"],
    "Testing":     ["Resolved", "In Progress"],  # tester can reject back
    "Resolved":    ["Closed"],
    "Closed":      [],  # terminal
}

# Priority labels for display
PRIORITY_LABELS = {
    "P1": "Critical (P1)",
    "P2": "High (P2)",
    "P3": "Medium (P3)",
    "P4": "Low (P4)",
}


def is_valid_transition(current_status, new_status):
    """Return True if the status change is allowed by the workflow."""
    return new_status in ALLOWED_TRANSITIONS.get(current_status, [])


def can_change_status(user, issue, new_status):
    """Check whether *user* may move *issue* to *new_status*.
    Returns (allowed: bool, reason: str).

    Role rules (PRD section 5):
      ADMIN / PROJECT_MANAGER – any allowed transition including Resolved→Closed
      DEVELOPER – only on own assigned issues: Open→In Progress, In Progress→Testing
      TESTER – only Testing→Resolved and Testing→In Progress
    """
    role = user["role"]
    current = issue["status"]

    # First check the transition itself is valid
    if not is_valid_transition(current, new_status):
        return False, f"Cannot move from '{current}' to '{new_status}'. Allowed: {ALLOWED_TRANSITIONS.get(current, [])}"

    if role in ("ADMIN", "PROJECT_MANAGER"):
        return True, "OK"

    if role == "DEVELOPER":
        # Developers can only change status of issues assigned to them
        if issue.get("assigned_to") != user["user_id"]:
            return False, "Developers can only update issues assigned to them."
        if (current, new_status) in [("Open", "In Progress"), ("In Progress", "Testing")]:
            return True, "OK"
        return False, f"Developers can only do Open→In Progress or In Progress→Testing."

    if role == "TESTER":
        if (current, new_status) in [("Testing", "Resolved"), ("Testing", "In Progress")]:
            return True, "OK"
        return False, f"Testers can only do Testing→Resolved or Testing→In Progress."

    return False, "Your role cannot change issue status."


def can_view_issue(user, issue):
    """DEVELOPER sees only assigned issues; others see all."""
    if user["role"] == "DEVELOPER":
        return issue.get("assigned_to") == user["user_id"]
    return True


def can_edit_issue(user, issue):
    """ADMIN / PM can edit any; TESTER only own reported; DEVELOPER cannot."""
    role = user["role"]
    if role in ("ADMIN", "PROJECT_MANAGER"):
        return True
    if role == "TESTER":
        return issue.get("reported_by") == user["user_id"]
    return False  # DEVELOPER cannot edit issue details


def can_delete_issue(user):
    """Only ADMIN and PROJECT_MANAGER can delete issues."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER")


def can_assign_issue(user):
    """Only ADMIN and PROJECT_MANAGER can assign/reassign issues."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER")


def can_create_issue(user):
    """ADMIN, PROJECT_MANAGER, and TESTER can create issues."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER", "TESTER")


def can_manage_users(user):
    """Only ADMIN can manage users."""
    return user["role"] == "ADMIN"


def can_manage_projects(user):
    """ADMIN and PROJECT_MANAGER can create/edit projects."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER")


def can_view_reports(user):
    """ADMIN and PROJECT_MANAGER can view reports."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER")


def can_view_database(user):
    """Only ADMIN can access the database page."""
    return user["role"] == "ADMIN"


# ---------------------------------------------------------------------------
# Sidebar menu items per role (PRD section 7)
# ---------------------------------------------------------------------------
ROLE_MENUS = {
    "ADMIN": [
        {"label": "Dashboard",  "icon": "bi-speedometer2", "url": "dashboard_bp.dashboard"},
        {"label": "Projects",   "icon": "bi-folder",       "url": "projects_bp.projects_list"},
        {"label": "Issues",     "icon": "bi-bug",          "url": "issues_bp.issues_list"},
        {"label": "Project Reports", "icon": "bi-file-earmark-bar-graph", "url": "project_reports_bp.project_report_page"},
        {"label": "Sprints",    "icon": "bi-kanban",       "url": "sprints_bp.sprint_list"},
        {"label": "Backlog",    "icon": "bi-list-ul",      "url": "sprints_bp.backlog"},
        {"label": "Users",      "icon": "bi-people",       "url": "users_bp.users_list"},
        {"label": "Reports",    "icon": "bi-bar-chart",    "url": "reports_bp.reports_page"},
        {"label": "Database",   "icon": "bi-database",     "url": "database_bp.database_page"},
        {"label": "Security",   "icon": "bi-shield-check", "url": "security_bp.security_dashboard"},
        {"label": "Settings",   "icon": "bi-gear",         "url": "settings_bp.settings"},
    ],
    "PROJECT_MANAGER": [
        {"label": "Dashboard",  "icon": "bi-speedometer2", "url": "dashboard_bp.dashboard"},
        {"label": "Projects",   "icon": "bi-folder",       "url": "projects_bp.projects_list"},
        {"label": "Issues",     "icon": "bi-bug",          "url": "issues_bp.issues_list"},
        {"label": "Project Reports", "icon": "bi-file-earmark-bar-graph", "url": "project_reports_bp.project_report_page"},
        {"label": "Sprints",    "icon": "bi-kanban",       "url": "sprints_bp.sprint_list"},
        {"label": "Backlog",    "icon": "bi-list-ul",      "url": "sprints_bp.backlog"},
        {"label": "Reports",    "icon": "bi-bar-chart",    "url": "reports_bp.reports_page"},
    ],
    "DEVELOPER": [
        {"label": "Dashboard",  "icon": "bi-speedometer2", "url": "dashboard_bp.dashboard"},
        {"label": "My Issues",  "icon": "bi-person-check", "url": "issues_bp.my_issues"},
        {"label": "Projects",   "icon": "bi-folder",       "url": "projects_bp.projects_list"},
    ],
    "TESTER": [
        {"label": "Dashboard",    "icon": "bi-speedometer2",     "url": "dashboard_bp.dashboard"},
        {"label": "Report Issue", "icon": "bi-plus-circle",      "url": "issues_bp.create_issue"},
        {"label": "Reported Issues","icon": "bi-file-earmark-text","url": "issues_bp.reported_issues"},
        {"label": "My Tests",     "icon": "bi-check2-square",    "url": "issues_bp.my_tests"},
        {"label": "Issues",       "icon": "bi-bug",              "url": "issues_bp.issues_list"},
    ],
}


def can_manage_sprints(user):
    """Only ADMIN and PROJECT_MANAGER create sprints and move issues into or out of them."""
    return user["role"] in ("ADMIN", "PROJECT_MANAGER")
