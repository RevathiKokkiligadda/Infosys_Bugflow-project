"""
routes/auth_routes.py – Login, register, logout, login-success screen.
Uses PyJWT only (no flask_jwt_extended).
"""
from flask import (
    Blueprint, request, redirect, url_for, flash,
    render_template, make_response, jsonify,
)
from security_log import log_event
from auth import hash_password, verify_password, create_token
import db

auth_bp = Blueprint("auth_bp", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    # Support both form and JSON
    if request.is_json:
        data = request.get_json()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        remember = data.get("remember", False)
    else:
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

    if not email or not password:
        if request.is_json:
            return jsonify({"error": "Email and password are required"}), 400
        flash("Please provide both email and password.", "danger")
        return redirect(url_for("auth_bp.login"))

    # Look up user – no fallback
    user = db.query(
        "SELECT user_id, name, email, password, role, is_active FROM users WHERE LOWER(email) = %s",
        (email,), one=True,
    )

    if not user or not verify_password(password, user["password"]):
        log_event("login_attempt", "Blocked", f"Failed login for {email}", actor_email=email)
        if request.is_json:
            return jsonify({"error": "Invalid email or password"}), 401
        flash("Invalid email or password.", "danger")
        return redirect(url_for("auth_bp.login"))

    if not user["is_active"]:
        if request.is_json:
            return jsonify({"error": "Account is deactivated"}), 401
        flash("Your account has been deactivated. Contact an admin.", "danger")
        return redirect(url_for("auth_bp.login"))

    # Create JWT
    token = create_token(user["user_id"], user["role"], remember=remember)

    if request.is_json:
        return jsonify({
            "message": "Login successful",
            "user_id": user["user_id"],
            "role": user["role"],
            "token": "Generated (JWT)",  # never expose the actual token in body
        }), 200

    # HTML: redirect to login-success page, set cookie
    resp = make_response(render_template(
        "login_success.html",
        user_name=user["name"],
        user_role=user["role"],
    ))
    max_age = 7 * 24 * 3600 if remember else 24 * 3600
    log_event("login_attempt", "Allowed", f"Login by {user['email']}", actor_id=user["user_id"], actor_email=user["email"])
    resp.set_cookie("jwt_token", token, httponly=True, samesite="Lax", max_age=max_age)
    return resp


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    if request.is_json:
        data = request.get_json()
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        confirm = data.get("confirm_password") or ""
    else:
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

    # Validation
    errors = []
    if not name:
        errors.append("Full name is required.")
    if not email:
        errors.append("Email is required.")
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if password != confirm:
        errors.append("Passwords do not match.")

    if errors:
        if request.is_json:
            return jsonify({"error": "; ".join(errors)}), 400
        for e in errors:
            flash(e, "danger")
        return redirect(url_for("auth_bp.register"))

    # Check duplicate email
    existing = db.query("SELECT user_id FROM users WHERE LOWER(email) = %s", (email,), one=True)
    if existing:
        if request.is_json:
            return jsonify({"error": "Email already registered"}), 400
        flash("Email already registered.", "warning")
        return redirect(url_for("auth_bp.register"))

    # Generate next user ID
    row = db.query(
        "SELECT user_id FROM users ORDER BY user_id DESC LIMIT 1", one=True
    )
    if row:
        num = int(row["user_id"].split("-")[1]) + 1
    else:
        num = 1
    new_id = f"USR-{num:03d}"

    # Role is ALWAYS TESTER for self-registration
    db.execute(
        """INSERT INTO users (user_id, name, email, password, role, is_active)
           VALUES (%s, %s, %s, %s, 'TESTER', TRUE)""",
        (new_id, name, email, hash_password(password)),
    )

    if request.is_json:
        return jsonify({"message": "Registration successful", "user_id": new_id}), 201
    flash("Registration successful! Please log in.", "success")
    return redirect(url_for("auth_bp.login"))


@auth_bp.route("/logout")
def logout():
    resp = make_response(redirect(url_for("auth_bp.login")))
    resp.set_cookie("jwt_token", "", expires=0)
    flash("Logged out successfully.", "info")
    return resp


# --- API mirror ---
@auth_bp.route("/api/login", methods=["POST"])
def api_login():
    """JSON-only login endpoint."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    remember = data.get("remember", False)

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = db.query(
        "SELECT user_id, name, email, password, role, is_active FROM users WHERE LOWER(email) = %s",
        (email,), one=True,
    )
    if not user or not verify_password(password, user["password"]):
        log_event("login_attempt", "Blocked", f"Failed login for {email}", actor_email=email)
        return jsonify({"error": "Invalid email or password"}), 401
    if not user["is_active"]:
        return jsonify({"error": "Account is deactivated"}), 401

    token = create_token(user["user_id"], user["role"], remember=remember)
    resp = jsonify({
        "message": "Login successful",
        "user_id": user["user_id"],
        "name": user["name"],
        "role": user["role"],
        "token": "Generated (JWT)",
    })
    max_age = 7 * 24 * 3600 if remember else 24 * 3600
    log_event("login_attempt", "Allowed", f"Login by {user['email']}", actor_id=user["user_id"], actor_email=user["email"])
    resp.set_cookie("jwt_token", token, httponly=True, samesite="Lax", max_age=max_age)
    return resp, 200
