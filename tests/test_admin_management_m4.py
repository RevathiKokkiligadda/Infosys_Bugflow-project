"""Milestone 4, Day 5: user and project management (Admin and Project Manager) and their rules.

Test rows use the prefix mgmt- (users) and MGMT (projects) and are removed afterwards.
"""
import uuid

import app as a
import db

ADMIN = "rajesh.kumar@bugflow.com"
PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"


def client_for(email, password=PASSWORD):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


def new_email():
    return f"mgmt-{uuid.uuid4().hex[:8]}@example.com"


def user_row(email):
    return db.query("SELECT * FROM users WHERE email = %s", (email,), one=True)


def test_admin_creates_a_user_with_a_hashed_password():
    email = new_email()
    client_for(ADMIN).post("/users/create", data={"name": "Mgmt Test", "email": email,
                                                  "password": "NewPass1!", "role": "DEVELOPER"})
    row = user_row(email)
    assert row is not None and row["role"] == "DEVELOPER" and row["is_active"] is True
    assert row["password"].startswith(("scrypt:", "pbkdf2:")) and "NewPass1!" not in row["password"]
    # the new account can log in
    assert client_for(email, "NewPass1!").get("/dashboard").status_code == 200


def test_missing_name_is_refused_with_a_message():
    email = new_email()
    res = client_for(ADMIN).post("/users/create", data={"name": "", "email": email,
                                                        "password": "NewPass1!", "role": "TESTER"},
                                 follow_redirects=True)
    assert "Name, email, and password are required" in res.get_data(as_text=True)
    assert user_row(email) is None


def test_duplicate_email_is_refused():
    res = client_for(ADMIN).post("/users/create", data={"name": "Dup", "email": ADMIN,
                                                        "password": "NewPass1!", "role": "TESTER"},
                                 follow_redirects=True)
    assert "Email already exists" in res.get_data(as_text=True)


def test_admin_changes_a_role_and_deactivates_a_user():
    email = new_email()
    admin = client_for(ADMIN)
    admin.post("/users/create", data={"name": "Mgmt Edit", "email": email,
                                      "password": "NewPass1!", "role": "TESTER"})
    user_id = user_row(email)["user_id"]
    admin.post(f"/users/{user_id}/edit", data={"name": "Mgmt Edited", "role": "DEVELOPER",
                                               "is_active": "true"})
    assert user_row(email)["role"] == "DEVELOPER"
    admin.post(f"/users/{user_id}/deactivate")
    assert user_row(email)["is_active"] is False
    blocked = a_client_login(email, "NewPass1!")
    assert "jwt_token=" not in " ".join(blocked.headers.getlist("Set-Cookie")) or \
        blocked.headers.get("Location", "").endswith("/login")


def a_client_login(email, password):
    client = a.app.test_client()
    return client.post("/login", data={"email": email, "password": password})


def test_only_admins_manage_users():
    for email in (PM, DEV):
        res = client_for(email).post("/users/create", data={"name": "Nope", "email": new_email(),
                                                            "password": "NewPass1!", "role": "TESTER"})
        assert res.status_code == 302


def test_project_manager_creates_and_edits_a_project():
    pm = client_for(PM)
    name = f"MGMT project {uuid.uuid4().hex[:6]}"
    pm.post("/projects/create", data={"project_name": name, "description": "Created in a test"})
    row = db.query("SELECT project_id FROM projects WHERE project_name = %s", (name,), one=True)
    assert row is not None
    pm.post(f"/projects/{row['project_id']}/edit", data={"project_name": name + " edited",
                                                         "description": "Edited", "project_manager": "",
                                                         "status": "Active"})
    assert db.query("SELECT project_name FROM projects WHERE project_id = %s",
                    (row["project_id"],), one=True)["project_name"] == name + " edited"


def test_project_name_is_required():
    res = client_for(PM).post("/projects/create", data={"project_name": "", "description": "x"},
                              follow_redirects=True)
    assert "Project name is required" in res.get_data(as_text=True)


def test_developer_cannot_create_projects():
    res = client_for(DEV).post("/projects/create", data={"project_name": "MGMT dev attempt",
                                                         "description": "x"})
    assert res.status_code == 302
    assert db.query("SELECT COUNT(*) AS n FROM projects WHERE project_name = 'MGMT dev attempt'",
                    one=True)["n"] == 0


def test_cleanup_management_test_data():
    db.execute("DELETE FROM users WHERE email LIKE %s", ("mgmt-%",))
    db.execute("DELETE FROM projects WHERE project_name LIKE %s", ("MGMT%",))
