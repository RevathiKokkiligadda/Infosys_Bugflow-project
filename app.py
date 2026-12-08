"""
app.py – Main Flask application for BugFlow.
Creates the Flask app, registers all blueprints, error handlers, and
injects template context (current user, sidebar menus, priority labels).
"""
import os

from flask import Flask, redirect, url_for, g, jsonify, render_template, request
from flask_cors import CORS

import config
from auth import get_current_user
from permissions import ROLE_MENUS, PRIORITY_LABELS

# Import blueprints
from routes.auth_routes import auth_bp
from routes.dashboard import dashboard_bp
from routes.issues import issues_bp
from routes.projects import projects_bp
from routes.users import users_bp
from routes.reports import reports_bp
from routes.database import database_bp
from routes.placeholder import placeholder_bp
from routes.collaboration import collab_bp
from routes.sprints import sprints_bp
from routes.admin_dashboard import admin_bp
from routes.github import github_bp
from routes.security import security_bp
from routes.settings import settings_bp
from routes.project_reports import project_reports_bp


def create_app():
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB per upload
    app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    CORS(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(issues_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(database_bp)
    app.register_blueprint(placeholder_bp)
    app.register_blueprint(collab_bp)
    app.register_blueprint(sprints_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(github_bp)
    app.register_blueprint(security_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(project_reports_bp)

    # Home route → redirect to dashboard (or login)
    @app.route("/")
    def home():
        return redirect(url_for("auth_bp.login"))

    # --- Template context: inject current_user and sidebar into every template ---
    @app.context_processor
    def inject_globals():
        user = get_current_user()
        sidebar = []
        if user:
            sidebar = ROLE_MENUS.get(user["role"], [])
        return {
            "current_user": user,
            "sidebar_menu": sidebar,
            "priority_labels": PRIORITY_LABELS,
        }

    # --- Error handlers ---
    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found"}), 404
        return render_template("error.html", code=404, message="Page not found"), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": f"Method {request.method} is not allowed here"}), 405
        return render_template("error.html", code=405, message="Method not allowed"), 405

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="Access denied"), 403

    @app.errorhandler(413)
    def too_large(e):
        return render_template("error.html", code=413, message="File is too large (limit 5 MB)"), 413

    @app.errorhandler(500)
    def server_error(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error"}), 500
        return render_template("error.html", code=500, message="Internal server error"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
