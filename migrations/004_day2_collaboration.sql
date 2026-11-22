-- Milestone 2, Day 2: comments, attachments and activity history.
CREATE TABLE IF NOT EXISTS comments (
    comment_id  SERIAL PRIMARY KEY,
    issue_id    TEXT NOT NULL REFERENCES issues(issue_id) ON DELETE CASCADE,
    author_id   TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    body        TEXT NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attachments (
    attachment_id   SERIAL PRIMARY KEY,
    issue_id        TEXT NOT NULL REFERENCES issues(issue_id) ON DELETE CASCADE,
    uploaded_by     TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    original_name   TEXT NOT NULL,
    stored_name     TEXT NOT NULL,
    content_type    TEXT,
    size_bytes      INTEGER,
    uploaded_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS issue_activity (
    activity_id SERIAL PRIMARY KEY,
    issue_id    TEXT NOT NULL REFERENCES issues(issue_id) ON DELETE CASCADE,
    actor_id    TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    action      TEXT NOT NULL,
    field_name  TEXT,
    old_value   TEXT,
    new_value   TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_activity_issue ON issue_activity (issue_id, created_at);
