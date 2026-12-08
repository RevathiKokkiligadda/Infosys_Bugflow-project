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
