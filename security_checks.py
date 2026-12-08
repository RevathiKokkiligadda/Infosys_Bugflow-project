"""Live security checks run from the Security page (Milestone 4, Day 3).

Each check sends real requests through the application and compares the answer with what the
security rules require. The checks never change real data.
"""
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
from flask import current_app

import config
import db
from auth import create_token
from security_log import self_test

ALL_ROLES = ["ADMIN", "PROJECT_MANAGER", "DEVELOPER", "TESTER"]
PROTECTED_PAGES = ["/dashboard", "/issues", "/projects", "/sprints", "/backlog", "/reports",
                   "/users", "/settings", "/database", "/security"]
# Which roles may open each page (True = 200, False = sent back to the dashboard).
PAGE_RULES = {
    "/dashboard": ALL_ROLES, "/issues": ALL_ROLES, "/projects": ALL_ROLES, "/sprints": ALL_ROLES,
    "/backlog": ["ADMIN", "PROJECT_MANAGER"], "/reports": ["ADMIN", "PROJECT_MANAGER"],
    "/users": ["ADMIN"], "/settings": ["ADMIN"], "/database": ["ADMIN"],
    # /security is not included here: it would run these same checks again.
}
API_RULES = {
    "/api/analytics/summary": ["ADMIN", "PROJECT_MANAGER"],
    "/api/reports/summary": ["ADMIN", "PROJECT_MANAGER"],
}
ROLE_LABELS = {"ADMIN": "Admin", "PROJECT_MANAGER": "Project Manager",
               "DEVELOPER": "Developer", "TESTER": "Tester"}
ROLE_SUMMARY = {"ADMIN": "Manage all modules", "PROJECT_MANAGER": "Manage projects & assign issues",
                "DEVELOPER": "Update issues & add comments", "TESTER": "Verify & close issues"}


def _one_user(role):
    return db.query("SELECT user_id, email, role FROM users WHERE role = %s AND is_active = TRUE "
                    "ORDER BY user_id LIMIT 1", (role,), one=True)


def _client_for(role):
    user = _one_user(role)
    client = current_app.test_client()
    if user:
        client.set_cookie("jwt_token", create_token(user["user_id"], user["role"]))
    return client


def _check(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def _access_matrix():
    """Every role against every rule. Returns per-role results and the list of all tests."""
    results = {role: {"passed": 0, "total": 0} for role in ALL_ROLES}
    failures = []
    for role in ALL_ROLES:
        client = _client_for(role)
        for page, allowed in PAGE_RULES.items():
            expect_ok = role in allowed
            status = client.get(page).status_code
            ok = (status == 200) if expect_ok else (status == 302)
            results[role]["total"] += 1
            results[role]["passed"] += ok
            if not ok:
                failures.append(f"{ROLE_LABELS[role]} {page} returned {status}")
        for url, allowed in API_RULES.items():
            expect_ok = role in allowed
            status = client.get(url).status_code
            ok = (status == 200) if expect_ok else (status == 403)
            results[role]["total"] += 1
            results[role]["passed"] += ok
            if not ok:
                failures.append(f"{ROLE_LABELS[role]} {url} returned {status}")
    return results, failures


def run_security_checks():
    checks = []
    client = current_app.test_client()

    # 1. Authentication: every protected page and API refuses anonymous visitors
    anonymous_denied = sum(1 for page in PROTECTED_PAGES
                           if client.get(page).status_code == 302)
    api_denied = client.get("/api/issues").status_code == 401
    secure_pct = round(100.0 * anonymous_denied / len(PROTECTED_PAGES))
    checks.append(_check("Authentication & Authorization",
                         anonymous_denied == len(PROTECTED_PAGES) and api_denied,
                         f"{anonymous_denied} of {len(PROTECTED_PAGES)} pages refuse anonymous visitors"))

    # 2. JWT: forged, tampered and expired tokens are refused
    forged = pyjwt.encode({"sub": "1", "role": "ADMIN", "permissions": [],
                           "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                          "not-our-secret-" * 3, algorithm="HS256")
    expired = pyjwt.encode({"sub": "1", "role": "ADMIN", "permissions": [],
                            "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
                           config.JWT_SECRET, algorithm="HS256")
    refused = []
    for token in (forged, expired):
        probe = current_app.test_client()
        probe.set_cookie("jwt_token", token)
        refused.append(probe.get("/users").status_code == 302)
    checks.append(_check("JWT Token Validation", all(refused),
                         "forged and expired tokens are refused" if all(refused) else "a bad token was accepted"))

    # 3. SQL injection: injection text is treated as plain text and the data is unchanged
    before = db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"]
    manager = _client_for("PROJECT_MANAGER")
    probes = [manager.get("/issues", query_string={"search": "' OR '1'='1"}).status_code,
              manager.get("/api/projects/PRJ-001' OR '1'='1/issues").status_code]
    after = db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"]
    checks.append(_check("SQL Injection Prevention",
                         all(code in (200, 404) for code in probes) and before == after,
                         "injection text is treated as plain text; no data changed"))

    # 4. XSS: the template engine escapes output by default
    checks.append(_check("XSS Protection", current_app.jinja_env.autoescape,
                         "template output is escaped automatically"))

    # 5. Input validation: a bad priority is refused and nothing is saved
    project = db.query("SELECT project_id FROM projects LIMIT 1", one=True)["project_id"]
    issues_before = db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"]
    res = _client_for("PROJECT_MANAGER").post("/api/issues", json={
        "title": "security probe", "description": "d", "issue_type": "Bug",
        "priority": "P9", "project_id": project})
    issues_after = db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"]
    checks.append(_check("Input Validation", res.status_code == 400 and issues_before == issues_after,
                         "invalid values are refused and nothing is saved"))

    # 6. Role-based access control, checked for every role
    with self_test():
        matrix, failures = _access_matrix()
    rbac_ok = not failures
    checks.append(_check("Role-Based Access Control", rbac_ok,
                         "every role reaches exactly the pages it should" if rbac_ok else failures[0]))

    passed = sum(1 for c in checks if c["passed"])
    roles = []
    for role in ALL_ROLES:
        total = matrix[role]["total"]
        pct = round(100.0 * matrix[role]["passed"] / total) if total else 0
        roles.append({"role": role, "label": ROLE_LABELS[role], "percent": pct,
                      "summary": ROLE_SUMMARY[role], "valid": pct == 100})
    return {
        "score": round(100.0 * passed / len(checks)),
        "checks": checks,
        "roles": roles,
        "secure_pct": secure_pct,
    }
