"""Security dashboard for Admins (Milestone 4, Day 3)."""
import threading

from flask import Blueprint, current_app, render_template

import security_log
from auth import login_required, roles_required
from security_checks import run_security_checks

security_bp = Blueprint("security_bp", __name__)


def _run_in_worker(app):
    """The checks send their own requests. They run in a separate thread so they do not
    share the request context of the page that started them."""
    result = {}

    def worker():
        with app.app_context():
            result["report"] = run_security_checks()

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join(timeout=120)
    if "report" not in result:
        raise RuntimeError("Security checks did not finish in time.")
    return result["report"]


@security_bp.route("/security")
@login_required
@roles_required("ADMIN")
def security_dashboard():
    report = _run_in_worker(current_app._get_current_object())
    return render_template("security.html", report=report,
                           events=security_log.recent_events(8),
                           counts=security_log.counts())
