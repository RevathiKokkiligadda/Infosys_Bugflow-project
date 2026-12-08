"""
auth.py – Authentication helpers for BugFlow.
Uses PyJWT (HS256) for tokens stored in HttpOnly cookie 'jwt_token'.
Also accepts 'Authorization: Bearer <token>' header.
Passwords are hashed with werkzeug.security.
"""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt as pyjwt  # PyJWT library – renamed to avoid shadowing
from flask import request, redirect, url_for, flash, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash

import config
import db


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------
def hash_password(plain):
    """Hash a plain-text password using werkzeug (pbkdf2)."""
    return generate_password_hash(plain)


def verify_password(plain, hashed):
    """Check a plain-text password against its hash."""
    return check_password_hash(hashed, plain)


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------
def create_token(user_id, role, remember=False):
    """Create a signed JWT containing user_id, role, and expiry."""
    hours = 168 if remember else 24  # 7 days if "remember me", else 1 day
    payload = {
        "user_id": user_id,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=hours),
    }
    return pyjwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def decode_token(token):
    """Decode and verify a JWT. Returns the payload dict or None."""
    try:
        return pyjwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
    except (pyjwt.ExpiredSignatureError, pyjwt.InvalidTokenError):
        return None


def _get_token():
    """Extract the JWT from the cookie or the Authorization header."""
    token = request.cookies.get("jwt_token")
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None


def _is_api():
    """Return True when the request is for the JSON API."""
    return request.path.startswith("/api/")


# ---------------------------------------------------------------------------
# current_user – set by login_required, available as g.user everywhere
# ---------------------------------------------------------------------------
def get_current_user():
    """Return the current user dict (from g) or None."""
    return getattr(g, "user", None)


# ---------------------------------------------------------------------------
# Decorators
# ---------------------------------------------------------------------------
def login_required(f):
    """Reject unauthenticated requests (401 for API, redirect for HTML)."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = _get_token()
        if not token:
            if _is_api():
                return jsonify({"error": "Authentication required"}), 401
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth_bp.login"))

        payload = decode_token(token)
        if not payload:
            if _is_api():
                return jsonify({"error": "Invalid or expired token"}), 401
            flash("Session expired. Please log in again.", "warning")
            return redirect(url_for("auth_bp.login"))

        # Load the full user row from the DB so templates can use it
        user = db.query(
            "SELECT user_id, name, email, role, is_active FROM users WHERE user_id = %s",
            (payload["user_id"],),
            one=True,
        )
        if not user or not user["is_active"]:
            if _is_api():
                return jsonify({"error": "Account deactivated"}), 401
            flash("Account deactivated. Contact an admin.", "danger")
            return redirect(url_for("auth_bp.login"))

        g.user = user  # available in routes and templates
        return f(*args, **kwargs)

    return decorated


def roles_required(*allowed_roles):
    """Only allow users whose role is in *allowed_roles*.
    Must be placed AFTER @login_required so g.user is set."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            denied_user = get_current_user()
            if denied_user and denied_user["role"] not in allowed_roles:
                from security_log import log_event
                log_event("role_access", "Blocked", f"Denied {request.path} to {denied_user['role']}",
                          actor_id=denied_user["user_id"], actor_email=denied_user["email"])
            user = get_current_user()
            if not user or user["role"] not in allowed_roles:
                if _is_api():
                    return jsonify({
                        "error": "Access denied",
                        "message": f"This action requires one of: {', '.join(allowed_roles)}"
                    }), 403
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for("dashboard_bp.dashboard"))
            return f(*args, **kwargs)
        return decorated
    return decorator
