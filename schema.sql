-- schema.sql – Creates all tables for BugFlow Milestone 1.
-- Safe to run multiple times (CREATE TABLE IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS users (
    user_id     TEXT PRIMARY KEY,           -- e.g. USR-001
    name        TEXT NOT NULL,
    email       TEXT UNIQUE NOT NULL,
    password    TEXT NOT NULL,              -- werkzeug hashed
    role        TEXT NOT NULL DEFAULT 'TESTER',
    department  TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    project_id      TEXT PRIMARY KEY,       -- e.g. PRJ-001
    project_name    TEXT NOT NULL,
    description     TEXT,
    project_manager TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    start_date      DATE,
    status          TEXT DEFAULT 'Active',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workflow_states (
    state_id        TEXT PRIMARY KEY,       -- e.g. ST-01
    state_name      TEXT NOT NULL,
    state_order     INTEGER NOT NULL,
    description     TEXT,
    is_initial      BOOLEAN DEFAULT FALSE,
    is_terminal     BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS issues (
    issue_id            TEXT PRIMARY KEY,   -- e.g. BUG-00001
    title               TEXT NOT NULL,
    description         TEXT,
    issue_type          TEXT NOT NULL DEFAULT 'Bug',
    severity            TEXT DEFAULT 'Medium',
    priority            TEXT DEFAULT 'P2',  -- P0, P1, P2, P3
    status              TEXT NOT NULL DEFAULT 'Open',
    project_id          TEXT REFERENCES projects(project_id) ON DELETE SET NULL,
    reported_by         TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    assigned_to         TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    sprint_id           TEXT,               -- plain text, FK to sprints later
    environment         TEXT,
    component           TEXT,
    affected_module     TEXT,
    business_impact     TEXT,
    steps_to_reproduce  TEXT,
    expected_result     TEXT,
    actual_result       TEXT,
    expected_benefit    TEXT,
    acceptance_criteria TEXT,
    debt_reason         TEXT,
    debt_impact         TEXT,
    resolution          TEXT,
    resolution_date     DATE,
    reopen_count        INTEGER DEFAULT 0,
    duplicate_of_issue_id TEXT,
    created_date        DATE DEFAULT CURRENT_DATE,
    updated_date        DATE,
    closed_date         DATE
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_issues_status      ON issues(status);
CREATE INDEX IF NOT EXISTS idx_issues_priority     ON issues(priority);
CREATE INDEX IF NOT EXISTS idx_issues_project      ON issues(project_id);
CREATE INDEX IF NOT EXISTS idx_issues_assigned     ON issues(assigned_to);
CREATE INDEX IF NOT EXISTS idx_issues_reported     ON issues(reported_by);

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

-- Milestone 2, Day 3: sprints and the sprint-to-issue link.
CREATE TABLE IF NOT EXISTS sprints (
    sprint_id   TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    start_date  DATE NOT NULL,
    end_date    DATE NOT NULL,
    created_by  TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date >= start_date)
);

DO $$
BEGIN
    -- Clear any sprint_id that points to a sprint that doesn't exist (none should exist yet).
    UPDATE issues SET sprint_id = NULL
    WHERE sprint_id IS NOT NULL AND sprint_id NOT IN (SELECT sprint_id FROM sprints);
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_issues_sprint') THEN
        ALTER TABLE issues ADD CONSTRAINT fk_issues_sprint
            FOREIGN KEY (sprint_id) REFERENCES sprints(sprint_id) ON DELETE SET NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_issues_sprint ON issues (sprint_id);

-- Milestone 3, Day 5: GitHub commits linked to issues.
CREATE TABLE IF NOT EXISTS issue_commits (
    commit_id    SERIAL PRIMARY KEY,
    issue_id     TEXT NOT NULL REFERENCES issues(issue_id) ON DELETE CASCADE,
    commit_sha   TEXT NOT NULL,
    message      TEXT,
    author       TEXT,
    commit_url   TEXT,
    repo         TEXT,
    committed_at TIMESTAMPTZ,
    received_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (issue_id, commit_sha)
);

CREATE INDEX IF NOT EXISTS idx_commits_issue ON issue_commits (issue_id);

-- Milestone 4, Day 3: security events (failed logins, denied access, login successes).
CREATE TABLE IF NOT EXISTS security_events (
    event_id     SERIAL PRIMARY KEY,
    event_time   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    event_type   TEXT NOT NULL,
    status       TEXT NOT NULL,
    details      TEXT,
    actor_id     TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    actor_email  TEXT,
    ip_address   TEXT
);
CREATE INDEX IF NOT EXISTS idx_security_events_time ON security_events (event_time DESC);
