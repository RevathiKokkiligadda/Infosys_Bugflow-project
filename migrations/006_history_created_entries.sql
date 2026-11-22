-- Milestone 2 UI update: give every issue a "created" entry in its history.
-- Issues loaded by import_data have no history yet, so one is added from created_date.
-- Safe to run more than once: only issues without a "created" entry get one.
INSERT INTO issue_activity (issue_id, actor_id, action, created_at)
SELECT i.issue_id, i.reported_by, 'created', i.created_date
FROM issues i
WHERE NOT EXISTS (
    SELECT 1 FROM issue_activity a WHERE a.issue_id = i.issue_id AND a.action = 'created'
);
