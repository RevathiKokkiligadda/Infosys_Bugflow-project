"""
routes/users.py – User management (ADMIN only): list, create, edit, change role, deactivate.
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, jsonify
from auth import login_required, roles_required, get_current_user, hash_password
import db

users_bp = Blueprint("users_bp", __name__)


@users_bp.route("/users")
@login_required
@roles_required("ADMIN")
def users_list():
    users = db.query(
        "SELECT user_id, name, email, role, department, is_active, created_at FROM users ORDER BY user_id"
    )
    return render_template("users.html", users=users)


@users_bp.route("/users/create", methods=["POST"])
@login_required
@roles_required("ADMIN")
def create_user():
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    role = request.form.get("role", "TESTER")

    if not name or not email or not password:
        flash("Name, email, and password are required.", "danger")
        return redirect(url_for("users_bp.users_list"))

    # Check duplicate
    if db.query("SELECT 1 FROM users WHERE LOWER(email) = %s", (email,), one=True):
        flash("Email already exists.", "warning")
        return redirect(url_for("users_bp.users_list"))

    # Next ID
    row = db.query("SELECT user_id FROM users ORDER BY user_id DESC LIMIT 1", one=True)
    num = int(row["user_id"].split("-")[1]) + 1 if row else 1
    uid = f"USR-{num:03d}"

    db.execute("""
        INSERT INTO users (user_id, name, email, password, role, is_active)
        VALUES (%s, %s, %s, %s, %s, TRUE)
    """, (uid, name, email, hash_password(password), role))

    flash(f"User {uid} ({name}) created.", "success")
    return redirect(url_for("users_bp.users_list"))


@users_bp.route("/users/<user_id>/edit", methods=["POST"])
@login_required
@roles_required("ADMIN")
def edit_user(user_id):
    name = (request.form.get("name") or "").strip()
    role = request.form.get("role")
    is_active = request.form.get("is_active") == "true"

    if name:
        db.execute("UPDATE users SET name = %s WHERE user_id = %s", (name, user_id))
    if role:
        db.execute("UPDATE users SET role = %s WHERE user_id = %s", (role, user_id))
    db.execute("UPDATE users SET is_active = %s WHERE user_id = %s", (is_active, user_id))

    flash(f"User {user_id} updated.", "success")
    return redirect(url_for("users_bp.users_list"))


@users_bp.route("/users/<user_id>/deactivate", methods=["POST"])
@login_required
@roles_required("ADMIN")
def deactivate_user(user_id):
    db.execute("UPDATE users SET is_active = FALSE WHERE user_id = %s", (user_id,))
    flash(f"User {user_id} deactivated.", "info")
    return redirect(url_for("users_bp.users_list"))
