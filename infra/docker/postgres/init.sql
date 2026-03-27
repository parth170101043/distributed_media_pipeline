CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY,
    type VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    input_bucket VARCHAR(255) NOT NULL,
    input_object_key TEXT NOT NULL,
    output_bucket VARCHAR(255),
    output_object_key TEXT,
    parameters JSONB,
    result_metadata JSONB,
    error_code VARCHAR(100),
    error_message TEXT,
    max_attempts INT NOT NULL,
    attempts_used INT NOT NULL,
    current_attempt_no INT,
    available_at TIMESTAMPTZ NOT NULL,
    claimed_by_worker VARCHAR(255),
    lease_expires_at TIMESTAMPTZ,
    last_heartbeat_at TIMESTAMPTZ,
    priority SMALLINT,
    idempotency_key VARCHAR(255),
    trace_id VARCHAR(255),
    submitted_by VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    version BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_attempts (
    id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    attempt_no INT NOT NULL,
    status VARCHAR(32) NOT NULL,
    worker_id VARCHAR(255),
    started_at TIMESTAMPTZ,
    last_heartbeat_at TIMESTAMPTZ,
    lease_expires_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    ffmpeg_command TEXT,
    exit_code INT,
    error_code VARCHAR(100),
    error_message TEXT,
    logs_object_key TEXT,
    attempt_metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_job_attempt UNIQUE (job_id, attempt_no)
);

CREATE INDEX IF NOT EXISTS idx_jobs_status_available_at
    ON jobs(status, available_at);

CREATE INDEX IF NOT EXISTS idx_jobs_status_lease_expires_at
    ON jobs(status, lease_expires_at);

CREATE INDEX IF NOT EXISTS idx_job_attempts_job_id
    ON job_attempts(job_id);