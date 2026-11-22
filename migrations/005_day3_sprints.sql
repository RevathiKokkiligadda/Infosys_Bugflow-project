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
