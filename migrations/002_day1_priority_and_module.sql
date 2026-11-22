-- Milestone 2, Day 1: priorities P1-P4 and the Affected Module field.
-- Safe to run more than once: the priority shift only happens the first time.

CREATE TABLE IF NOT EXISTS schema_migrations (
    name        TEXT PRIMARY KEY,
    applied_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE name = 'm2_day1_priority_p1_p4') THEN
        UPDATE issues SET priority = CASE priority
            WHEN 'P0' THEN 'P1'
            WHEN 'P1' THEN 'P2'
            WHEN 'P2' THEN 'P3'
            WHEN 'P3' THEN 'P4'
            ELSE priority
        END;
        INSERT INTO schema_migrations (name) VALUES ('m2_day1_priority_p1_p4');
    END IF;
END $$;

ALTER TABLE issues ADD COLUMN IF NOT EXISTS affected_module TEXT;
