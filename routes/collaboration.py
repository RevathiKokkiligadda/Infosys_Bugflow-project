"""Comments and attachments on an issue (Milestone 2, Day 2)."""
import os
import uuid

from flask import (Blueprint, current_app, flash, redirect, request,
                   send_from_directory, url_for)
from werkzeug.utils import secure_filename

import db
import permissions as perms
from activity import log_activity
from auth import get_current_user, login_required

collab_bp = Blueprint("collab_bp", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf", "txt", "log", "csv"}


def _load_issue(issue_id):
    return db.query("SELECT * FROM issues WHERE issue_id = %s", (issue_id,), one=True)


def _upload_folder():
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    return folder


@collab_bp.route("/issues/<issue_id>/comments", methods=["POST"])
@login_required
def add_comment(issue_id):
    user = get_current_user()
    issue = _load_issue(issue_id)
    if not issue or not perms.can_view_issue(user, issue):
        flash("You do not have access to this issue.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))

    body = (request.form.get("body") or "").strip()
    if not body:
        flash("A comment cannot be empty.", "warning")
    else:
        db.execute("INSERT INTO comments (issue_id, author_id, body) VALUES (%s, %s, %s)",
                   (issue_id, user["user_id"], body))
        log_activity(issue_id, user["user_id"], "commented")
        flash("Comment added.", "success")
    return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id) + "#comments")


@collab_bp.route("/issues/<issue_id>/attachments", methods=["POST"])
@login_required
def upload_attachment(issue_id):
    user = get_current_user()
    issue = _load_issue(issue_id)
    if not issue or not perms.can_view_issue(user, issue):
        flash("You do not have access to this issue.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))

    file = request.files.get("file")
    if not file or not file.filename:
        flash("Choose a file to upload.", "warning")
        return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id) + "#attachments")

    original = secure_filename(file.filename)
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in ALLOWED_EXTENSIONS:
        flash("File type not allowed. Use: " + ", ".join(sorted(ALLOWED_EXTENSIONS)) + ".", "danger")
        return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id) + "#attachments")

    stored = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(_upload_folder(), stored)
    file.save(path)
    db.execute(
        """INSERT INTO attachments (issue_id, uploaded_by, original_name, stored_name, content_type, size_bytes)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (issue_id, user["user_id"], original, stored, file.mimetype, os.path.getsize(path)),
    )
    log_activity(issue_id, user["user_id"], "attachment_added", "Attachment", None, original)
    flash("File uploaded.", "success")
    return redirect(url_for("issues_bp.issue_detail", issue_id=issue_id) + "#attachments")


@collab_bp.route("/attachments/<int:attachment_id>")
@login_required
def download_attachment(attachment_id):
    user = get_current_user()
    att = db.query("SELECT * FROM attachments WHERE attachment_id = %s", (attachment_id,), one=True)
    if not att:
        flash("Attachment not found.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))
    issue = _load_issue(att["issue_id"])
    if not issue or not perms.can_view_issue(user, issue):
        flash("You do not have access to this file.", "danger")
        return redirect(url_for("dashboard_bp.dashboard"))
    return send_from_directory(_upload_folder(), att["stored_name"],
                               as_attachment=True, download_name=att["original_name"])
