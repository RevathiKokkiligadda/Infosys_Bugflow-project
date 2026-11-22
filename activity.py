"""Issue activity history: records who changed what on an issue, and when."""
import db

# Fields whose changes are written to the history, with a readable label.
TRACKED_FIELDS = {
    "title": "Title",
    "description": "Description",
    "issue_type": "Type",
    "severity": "Severity",
    "priority": "Priority",
    "project_id": "Project",
    "component": "Component",
    "affected_module": "Module",
    "environment": "Environment",
    "business_impact": "Business impact",
    "steps_to_reproduce": "Steps to reproduce",
    "expected_result": "Expected result",
    "actual_result": "Actual result",
    "expected_benefit": "Expected benefit",
    "acceptance_criteria": "Acceptance criteria",
    "debt_reason": "Debt reason",
    "debt_impact": "Debt impact",
}


def _text(value):
    return None if value is None else str(value)


def log_activity(issue_id, actor_id, action, field_name=None, old_value=None, new_value=None):
    """Add one row to the issue history."""
    db.execute(
        """INSERT INTO issue_activity (issue_id, actor_id, action, field_name, old_value, new_value)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (issue_id, actor_id, action, field_name, _text(old_value), _text(new_value)),
    )


def log_field_changes(issue_id, actor_id, before, after):
    """Write one history row for each tracked field whose value changed."""
    for field, label in TRACKED_FIELDS.items():
        if field not in after:
            continue
        old, new = _text(before.get(field)), _text(after[field])
        if (old or "") != (new or ""):
            log_activity(issue_id, actor_id, "updated", label, old, new)


def user_name(user_id):
    """Readable name for a user id, used in the history."""
    if not user_id:
        return "Unassigned"
    row = db.query("SELECT name FROM users WHERE user_id = %s", (user_id,), one=True)
    return row["name"] if row else user_id
