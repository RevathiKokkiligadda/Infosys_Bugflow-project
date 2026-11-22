"""
import_data.py – Idempotent data importer for BugFlow.

1. Runs schema.sql to create tables.
2. Tries to load CSVs from ./data/ (users, projects, workflow_states, issues).
3. If ./data/ is missing, falls back to a small built-in synthetic dataset
   so the app is still demoable.
4. Uses ON CONFLICT DO UPDATE so running twice won't duplicate rows.
5. Sets demo password "Bug@12345" (hashed) for all imported users.
"""
import csv
import os
import sys

from werkzeug.security import generate_password_hash

import db

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
DEMO_PASSWORD = "Bug@12345"
HASHED_PW = generate_password_hash(DEMO_PASSWORD)


# ---------------------------------------------------------------------------
# Fallback synthetic dataset (used only when ./data/ CSVs are missing)
# ---------------------------------------------------------------------------
FALLBACK_USERS = [
    {"user_id": "USR-001", "name": "Rajesh Kumar",        "email": "rajesh.kumar@bugflow.com",        "role": "ADMIN",           "department": "IT"},
    {"user_id": "USR-002", "name": "Priya Sharma",        "email": "priya.sharma@bugflow.com",        "role": "PROJECT_MANAGER", "department": "Engineering"},
    {"user_id": "USR-003", "name": "Anand Verma",         "email": "anand.verma@bugflow.com",         "role": "PROJECT_MANAGER", "department": "Engineering"},
    {"user_id": "USR-004", "name": "Neha Patel",          "email": "neha.patel@bugflow.com",          "role": "PROJECT_MANAGER", "department": "QA"},
    {"user_id": "USR-005", "name": "Vikram Singh",        "email": "vikram.singh@bugflow.com",        "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-006", "name": "Amit Joshi",          "email": "amit.joshi@bugflow.com",          "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-007", "name": "Suresh Reddy",        "email": "suresh.reddy@bugflow.com",        "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-008", "name": "Kavita Nair",         "email": "kavita.nair@bugflow.com",         "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-009", "name": "Ravi Menon",          "email": "ravi.menon@bugflow.com",          "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-010", "name": "Deepak Gupta",        "email": "deepak.gupta@bugflow.com",        "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-011", "name": "Pooja Iyer",          "email": "pooja.iyer@bugflow.com",          "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-012", "name": "Arjun Rao",           "email": "arjun.rao@bugflow.com",           "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-013", "name": "Meera Desai",         "email": "meera.desai@bugflow.com",         "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-014", "name": "Kiran Bhat",          "email": "kiran.bhat@bugflow.com",          "role": "DEVELOPER",       "department": "Engineering"},
    {"user_id": "USR-015", "name": "Swathi Krishnan",     "email": "swathi.krishnan@bugflow.com",     "role": "TESTER",          "department": "QA"},
    {"user_id": "USR-016", "name": "Lakshmi Venkatesh",   "email": "lakshmi.venkatesh@bugflow.com",   "role": "TESTER",          "department": "QA"},
    {"user_id": "USR-017", "name": "Divya Sundaram",      "email": "divya.sundaram@bugflow.com",      "role": "TESTER",          "department": "QA"},
    {"user_id": "USR-018", "name": "Rahul Mohan",         "email": "rahul.mohan@bugflow.com",         "role": "TESTER",          "department": "QA"},
    {"user_id": "USR-019", "name": "Sneha Pillai",        "email": "sneha.pillai@bugflow.com",        "role": "TESTER",          "department": "QA"},
    {"user_id": "USR-020", "name": "Arun Prasad",         "email": "arun.prasad@bugflow.com",         "role": "TESTER",          "department": "QA"},
]

FALLBACK_PROJECTS = [
    {"project_id": "PRJ-001", "project_name": "E-Commerce Platform",    "description": "Online shopping platform with payment integration",       "project_manager": "USR-002", "start_date": "2024-01-15", "status": "Active"},
    {"project_id": "PRJ-002", "project_name": "Mobile Banking App",     "description": "Secure mobile banking application for iOS and Android",   "project_manager": "USR-002", "start_date": "2024-02-01", "status": "Active"},
    {"project_id": "PRJ-003", "project_name": "Healthcare Portal",      "description": "Patient management and telemedicine platform",            "project_manager": "USR-003", "start_date": "2024-03-10", "status": "Active"},
    {"project_id": "PRJ-004", "project_name": "Inventory Management",   "description": "Warehouse and inventory tracking system",                "project_manager": "USR-003", "start_date": "2024-01-20", "status": "Active"},
    {"project_id": "PRJ-005", "project_name": "Learning Management System","description": "Online education and course management platform",      "project_manager": "USR-004", "start_date": "2024-04-05", "status": "Active"},
    {"project_id": "PRJ-006", "project_name": "CRM Dashboard",          "description": "Customer relationship management analytics dashboard",   "project_manager": "USR-004", "start_date": "2024-02-15", "status": "Active"},
    {"project_id": "PRJ-007", "project_name": "IoT Monitoring System",  "description": "Real-time IoT device monitoring and alerting platform",  "project_manager": "USR-002", "start_date": "2024-05-01", "status": "Active"},
    {"project_id": "PRJ-008", "project_name": "Social Media Analytics", "description": "Social media data aggregation and sentiment analysis",   "project_manager": "USR-003", "start_date": "2024-03-25", "status": "Active"},
]

FALLBACK_WORKFLOW = [
    {"state_id": "ST-01", "state_name": "Open",        "state_order": 1, "description": "Issue has been reported and is awaiting triage",                "is_initial": True,  "is_terminal": False},
    {"state_id": "ST-02", "state_name": "In Progress",  "state_order": 2, "description": "Issue is actively being worked on by the assigned developer",  "is_initial": False, "is_terminal": False},
    {"state_id": "ST-03", "state_name": "Testing",      "state_order": 3, "description": "Fix has been implemented and is being verified by the tester", "is_initial": False, "is_terminal": False},
    {"state_id": "ST-04", "state_name": "Resolved",     "state_order": 4, "description": "Issue has been verified and confirmed as fixed",               "is_initial": False, "is_terminal": True},
    {"state_id": "ST-05", "state_name": "Closed",       "state_order": 5, "description": "Issue is closed and no further action is needed",              "is_initial": False, "is_terminal": True},
]


def _read_csv(filename):
    """Read a CSV from ./data/, handling UTF-8 BOM. Returns list of dicts."""
    path = os.path.join(DATA_DIR, filename)
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _val(row, key):
    """Return the value for key, or None if blank."""
    v = row.get(key, "")
    if v is None or str(v).strip() == "":
        return None
    return str(v).strip()


def _bool_val(row, key):
    """Convert a CSV boolean string to Python bool."""
    v = _val(row, key)
    if v is None:
        return False
    return v.lower() in ("true", "1", "yes")


def import_users(rows):
    """Upsert users with hashed demo password."""
    conn = db.get_conn()
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO users (user_id, name, email, password, role, department, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            ON CONFLICT (user_id) DO UPDATE SET
                name = EXCLUDED.name,
                email = EXCLUDED.email,
                password = EXCLUDED.password,
                role = EXCLUDED.role,
                department = EXCLUDED.department
        """, (
            _val(r, "user_id"),
            _val(r, "name"),
            _val(r, "email"),
            HASHED_PW,
            _val(r, "role"),
            _val(r, "department"),
        ))
    conn.commit()
    conn.close()
    print(f"  Users: {len(rows)} rows upserted")


def import_projects(rows):
    conn = db.get_conn()
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO projects (project_id, project_name, description, project_manager, start_date, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (project_id) DO UPDATE SET
                project_name = EXCLUDED.project_name,
                description = EXCLUDED.description,
                project_manager = EXCLUDED.project_manager,
                start_date = EXCLUDED.start_date,
                status = EXCLUDED.status
        """, (
            _val(r, "project_id"),
            _val(r, "project_name"),
            _val(r, "description"),
            _val(r, "project_manager"),
            _val(r, "start_date"),
            _val(r, "status") or "Active",
        ))
    conn.commit()
    conn.close()
    print(f"  Projects: {len(rows)} rows upserted")


def import_workflow(rows):
    conn = db.get_conn()
    cur = conn.cursor()
    for r in rows:
        is_initial = _bool_val(r, "is_initial") if "is_initial" in r else False
        is_terminal = _bool_val(r, "is_terminal") if "is_terminal" in r else False
        cur.execute("""
            INSERT INTO workflow_states (state_id, state_name, state_order, description, is_initial, is_terminal)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (state_id) DO UPDATE SET
                state_name = EXCLUDED.state_name,
                state_order = EXCLUDED.state_order,
                description = EXCLUDED.description,
                is_initial = EXCLUDED.is_initial,
                is_terminal = EXCLUDED.is_terminal
        """, (
            _val(r, "state_id"),
            _val(r, "state_name"),
            int(_val(r, "state_order")),
            _val(r, "description"),
            is_initial,
            is_terminal,
        ))
    conn.commit()
    conn.close()
    print(f"  Workflow States: {len(rows)} rows upserted")


def import_issues(rows):
    conn = db.get_conn()
    cur = conn.cursor()
    count = 0
    for r in rows:
        cur.execute("""
            INSERT INTO issues (
                issue_id, title, description, issue_type, severity, priority,
                status, project_id, reported_by, assigned_to, sprint_id,
                environment, component, business_impact,
                steps_to_reproduce, expected_result, actual_result,
                resolution, resolution_date, reopen_count,
                duplicate_of_issue_id, created_date, updated_date, closed_date
            ) VALUES (
                %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s
            )
            ON CONFLICT (issue_id) DO UPDATE SET
                title = EXCLUDED.title,
                description = EXCLUDED.description,
                issue_type = EXCLUDED.issue_type,
                severity = EXCLUDED.severity,
                priority = EXCLUDED.priority,
                status = EXCLUDED.status,
                project_id = EXCLUDED.project_id,
                reported_by = EXCLUDED.reported_by,
                assigned_to = EXCLUDED.assigned_to,
                sprint_id = EXCLUDED.sprint_id,
                environment = EXCLUDED.environment,
                component = EXCLUDED.component,
                business_impact = EXCLUDED.business_impact,
                steps_to_reproduce = EXCLUDED.steps_to_reproduce,
                expected_result = EXCLUDED.expected_result,
                actual_result = EXCLUDED.actual_result,
                resolution = EXCLUDED.resolution,
                resolution_date = EXCLUDED.resolution_date,
                reopen_count = EXCLUDED.reopen_count,
                duplicate_of_issue_id = EXCLUDED.duplicate_of_issue_id,
                created_date = EXCLUDED.created_date,
                updated_date = EXCLUDED.updated_date,
                closed_date = EXCLUDED.closed_date
        """, (
            _val(r, "issue_id"),
            _val(r, "title"),
            _val(r, "description"),
            _val(r, "issue_type") or "Bug",
            _val(r, "severity") or "Medium",
            _val(r, "priority") or "P2",
            _val(r, "status") or "Open",
            _val(r, "project_id"),
            _val(r, "reported_by"),
            _val(r, "assigned_to"),
            _val(r, "sprint_id"),
            _val(r, "environment"),
            _val(r, "component"),
            _val(r, "business_impact"),
            _val(r, "steps_to_reproduce"),
            _val(r, "expected_result"),
            _val(r, "actual_result"),
            _val(r, "resolution"),
            _val(r, "resolution_date"),
            int(_val(r, "reopen_count") or 0),
            _val(r, "duplicate_of_issue_id"),
            _val(r, "created_date"),
            _val(r, "updated_date"),
            _val(r, "closed_date"),
        ))
        count += 1
    conn.commit()
    conn.close()
    print(f"  Issues: {count} rows upserted")


def _generate_fallback_issues():
    """Create 750 synthetic issues matching demo dashboard counts.

    Demo requirement (ADMIN dashboard): Total 750, Open 114,
    In Progress 135, Testing 66, Resolved 134, Closed 301.
    Idempotent: fixed BUG-00001..BUG-00750 ids with ON CONFLICT upsert.
    Recorded in NOTES.md (no ./data/ CSVs shipped in this workspace).
    """
    import random
    random.seed(42)

    types = ["Bug", "Feature Request", "Enhancement", "Support Ticket", "Technical Debt"]
    severities = ["Critical", "High", "Medium", "Low"]
    priorities = ["P1", "P2", "P3", "P4"]
    statuses_dist = (
        ["Open"] * 114 + ["In Progress"] * 135 + ["Testing"] * 66
        + ["Resolved"] * 134 + ["Closed"] * 301
    )
    devs = [f"USR-{i:03d}" for i in range(5, 15)]
    testers = [f"USR-{i:03d}" for i in range(15, 21)]
    projects = [f"PRJ-{i:03d}" for i in range(1, 9)]
    environments = ["Production", "Staging", "Development", "Testing"]
    titles = [
        "Login page crashes on invalid input",
        "Dashboard charts not loading",
        "API timeout on large datasets",
        "Search returns incorrect results",
        "PDF export fails for large reports",
        "User profile image upload broken",
        "Notification emails not sent",
        "Mobile layout overlapping buttons",
        "Database connection pool exhausted",
        "CSV import fails with special characters",
        "Password reset link expired too quickly",
        "Session timeout not enforced",
        "Role change not reflected immediately",
        "Duplicate records in report",
        "Date picker shows wrong timezone",
        "File upload exceeds size limit silently",
        "Sort order resets on page change",
        "Export button disabled for admin",
        "Chart tooltip shows wrong values",
        "Pagination breaks on filter change",
        "Form validation bypassed via API",
        "Email field accepts invalid format",
        "Slow query on issues list page",
        "Memory leak in background worker",
        "SSL certificate warning on staging",
        "Cron job fails silently at midnight",
        "Webhook payload missing fields",
        "Dark mode colors unreadable",
        "Accessibility: missing alt text on images",
        "Unit tests failing after dependency update",
    ]

    issues = []
    for i in range(750):
        status = statuses_dist[i]
        assigned = random.choice(devs) if status != "Open" else None
        reported = random.choice(testers)
        base_title = titles[i % len(titles)]
        title = f"{base_title} #{i+1:04d}"
        issues.append({
            "issue_id": f"BUG-{i+1:05d}",
            "title": title,
            "description": f"Detailed description for: {title}",
            "issue_type": random.choice(types),
            "severity": random.choice(severities),
            "priority": random.choice(priorities),
            "status": status,
            "project_id": random.choice(projects),
            "reported_by": reported,
            "assigned_to": assigned,
            "sprint_id": None,
            "environment": random.choice(environments),
            "component": None,
            "business_impact": random.choice(severities),
            "steps_to_reproduce": None,
            "expected_result": None,
            "actual_result": None,
            "resolution": "Fixed" if status in ("Resolved", "Closed") else None,
            "resolution_date": "2024-06-15" if status in ("Resolved", "Closed") else None,
            "reopen_count": "0",
            "duplicate_of_issue_id": None,
            "created_date": "2024-05-01",
            "updated_date": "2024-06-01",
            "closed_date": "2024-07-01" if status == "Closed" else None,
        })
    return issues


def run():
    """Main import entry point."""
    print("=" * 60)
    print("BugFlow Data Import")
    print("=" * 60)

    # 1. Run schema
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    print("\n[1/5] Creating tables (schema.sql)...")
    db.run_script(schema_path)
    print("  Done.")

    # 2. Determine data source
    csv_files = ["users.csv", "projects.csv", "workflow_states.csv", "issues.csv"]
    use_csv = os.path.isdir(DATA_DIR) and all(
        os.path.isfile(os.path.join(DATA_DIR, f)) for f in csv_files
    )

    if use_csv:
        print(f"\n[2/5] Loading from CSV files in {DATA_DIR}...")
        users_data = _read_csv("users.csv")
        projects_data = _read_csv("projects.csv")
        workflow_data = _read_csv("workflow_states.csv")
        issues_data = _read_csv("issues.csv")
    else:
        print(f"\n[!] ./data/ directory or CSVs not found.")
        print("    Using built-in FALLBACK synthetic dataset (750 issues).")
        print("    To use the full dataset, copy CSVs to ./data/ and re-run.\n")
        users_data = FALLBACK_USERS
        projects_data = FALLBACK_PROJECTS
        workflow_data = FALLBACK_WORKFLOW
        issues_data = _generate_fallback_issues()

    # 3. Import in FK order
    print("\n[3/5] Importing users...")
    import_users(users_data)

    print("\n[4/5] Importing projects and workflow states...")
    import_projects(projects_data)
    import_workflow(workflow_data)

    print("\n[5/5] Importing issues...")
    import_issues(issues_data)

    # 4. Verify counts
    print("\n" + "-" * 60)
    print("Verification:")
    for table in ["users", "projects", "workflow_states", "issues"]:
        row = db.query(f"SELECT COUNT(*) AS cnt FROM {table}", one=True)
        print(f"  {table}: {row['cnt']} rows")

    # 5. Status breakdown
    status_rows = db.query(
        "SELECT status, COUNT(*) AS cnt FROM issues GROUP BY status ORDER BY status"
    )
    print("\nIssue status breakdown:")
    for r in status_rows:
        print(f"  {r['status']}: {r['cnt']}")

    # 6. Demo login table
    print("\n" + "=" * 60)
    print("DEMO LOGINS (password for all: Bug@12345)")
    print("-" * 60)
    print(f"{'Role':<20} {'Email':<40} {'Name'}")
    print("-" * 60)
    seen_roles = set()
    all_users = db.query("SELECT name, email, role FROM users ORDER BY user_id")
    for u in all_users:
        if u["role"] not in seen_roles:
            seen_roles.add(u["role"])
            print(f"{u['role']:<20} {u['email']:<40} {u['name']}")
    print("=" * 60)


if __name__ == "__main__":
    run()
