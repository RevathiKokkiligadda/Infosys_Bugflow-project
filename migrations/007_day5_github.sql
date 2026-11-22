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
