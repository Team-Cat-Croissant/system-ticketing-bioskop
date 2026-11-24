CREATE TABLE staff_users (
    staff_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9][a-z0-9_.-]{0,79}$'),
    password_hash TEXT NOT NULL,
    role VARCHAR(24) NOT NULL CHECK (role IN ('cashier', 'operations_admin', 'manager')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    failed_attempts SMALLINT NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 5),
    locked_until TIMESTAMPTZ
);

CREATE TABLE staff_sessions (
    token_hash CHAR(64) PRIMARY KEY,
    staff_id BIGINT NOT NULL REFERENCES staff_users (staff_id),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX ix_staff_sessions_staff_id ON staff_sessions (staff_id);

CREATE TABLE staff_audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    staff_id BIGINT NOT NULL REFERENCES staff_users (staff_id),
    action TEXT NOT NULL,
    target_id BIGINT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
