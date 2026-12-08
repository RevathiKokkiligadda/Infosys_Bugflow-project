-- Milestone 4, Day 2: indexes for the queries the dashboard, list, analytics and reports run.
-- Safe to run more than once.

-- Filters and groupings used by the issue list, dashboard, analytics and reports
CREATE INDEX IF NOT EXISTS idx_issues_status        ON issues (status);
CREATE INDEX IF NOT EXISTS idx_issues_priority      ON issues (priority);
CREATE INDEX IF NOT EXISTS idx_issues_severity      ON issues (severity);
CREATE INDEX IF NOT EXISTS idx_issues_type          ON issues (issue_type);
CREATE INDEX IF NOT EXISTS idx_issues_module        ON issues (affected_module);
CREATE INDEX IF NOT EXISTS idx_issues_assignee      ON issues (assigned_to);
CREATE INDEX IF NOT EXISTS idx_issues_project_status ON issues (project_id, status);
CREATE INDEX IF NOT EXISTS idx_issues_created       ON issues (created_date DESC);
CREATE INDEX IF NOT EXISTS idx_issues_resolved      ON issues (resolution_date);

-- Text search (title and issue ID with ILIKE '%text%') cannot use a normal index.
-- A trigram index lets PostgreSQL search inside the text.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS idx_issues_title_trgm    ON issues USING gin (title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_issues_id_trgm       ON issues USING gin (issue_id gin_trgm_ops);

ANALYZE issues;
