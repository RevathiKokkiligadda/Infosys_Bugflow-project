"""Security events: records failed logins, denied access and successful logins, and reads them back."""
import contextlib
import threading

from flask import has_request_context, request

import db

_local = threading.local()


@contextlib.contextmanager
def self_test():
    """Events caused by the Security page's own checks are not recorded as real threats."""
    _local.suppress = True
    try:
        yield
    finally:
        _local.suppress = False


def log_event(event_type, status, details, actor_id=None, actor_email=None):
    if getattr(_local, "suppress", False):
        return
    ip = request.remote_addr if has_request_context() else None
    db.execute(
        """INSERT INTO security_events (event_type, status, details, actor_id, actor_email, ip_address)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (event_type, status, details, actor_id, actor_email, ip))


def recent_events(limit=8):
    return db.query("""SELECT event_time, event_type, status, details
                       FROM security_events ORDER BY event_time DESC, event_id DESC LIMIT %s""", (limit,))


def counts():
    """Threats in the last 24 hours, and failed logins this week compared with last week."""
    threats = db.query("""SELECT COUNT(*) AS n FROM security_events
                          WHERE status = 'Blocked' AND event_time >= NOW() - INTERVAL '24 hours'""", one=True)["n"]
    this_week = db.query("""SELECT COUNT(*) AS n FROM security_events WHERE event_type = 'login_attempt'
                            AND status = 'Blocked' AND event_time >= NOW() - INTERVAL '7 days'""", one=True)["n"]
    last_week = db.query("""SELECT COUNT(*) AS n FROM security_events WHERE event_type = 'login_attempt'
                            AND status = 'Blocked' AND event_time >= NOW() - INTERVAL '14 days'
                            AND event_time < NOW() - INTERVAL '7 days'""", one=True)["n"]
    if last_week:
        change = round(100.0 * (this_week - last_week) / last_week)
        change_text = f"{change:+d}% vs last week"
    else:
        change_text = "no failures last week" if not this_week else "new this week"
    return {"threats": threats, "auth_failures": this_week, "auth_change": change_text}
