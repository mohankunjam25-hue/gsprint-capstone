-- GroupSprint PostgreSQL Schema (19 tables)
-- Synchronized with SQLAlchemy ORM models under app/models/

CREATE TABLE IF NOT EXISTS campuses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    location VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS subjects (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(120) UNIQUE,
    name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'student',
    campus_id INTEGER REFERENCES campuses(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pods (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    invite_code VARCHAR(8) NOT NULL UNIQUE,
    created_by INTEGER NOT NULL REFERENCES users(id),
    campus_id INTEGER NOT NULL REFERENCES campuses(id),
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    current_streak INTEGER NOT NULL DEFAULT 0,
    best_streak INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pod_members (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL REFERENCES pods(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    role VARCHAR(20) NOT NULL DEFAULT 'member',
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    left_at TIMESTAMPTZ,
    CONSTRAINT uq_pod_member UNIQUE (pod_id, user_id)
);

CREATE TABLE IF NOT EXISTS weekly_pledges (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL REFERENCES pods(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    week_key VARCHAR(10) NOT NULL,
    target_sessions INTEGER NOT NULL DEFAULT 5,
    effective_target_sessions INTEGER NOT NULL DEFAULT 5,
    target_minutes INTEGER NOT NULL,
    effective_target_minutes INTEGER NOT NULL,
    is_prorated BOOLEAN NOT NULL DEFAULT FALSE,
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_weekly_pledge UNIQUE (pod_id, user_id, week_key)
);

CREATE TABLE IF NOT EXISTS rescues (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL REFERENCES pods(id),
    requester_id INTEGER NOT NULL REFERENCES users(id),
    helper_id INTEGER REFERENCES users(id),
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    topic_note VARCHAR(500) NOT NULL,
    week_key VARCHAR(8) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    completed_at TIMESTAMPTZ,
    duration_minutes INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT check_rescue_status CHECK (status IN ('open', 'completed', 'expired')),
    CONSTRAINT check_rescue_not_self CHECK (helper_id IS NULL OR helper_id != requester_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_rescue_one_open_per_week
    ON rescues (pod_id, requester_id, week_key)
    WHERE status = 'open';

CREATE TABLE IF NOT EXISTS checkins (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    pod_id INTEGER REFERENCES pods(id),
    subject_id INTEGER REFERENCES subjects(id),
    rescue_id INTEGER REFERENCES rescues(id),
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ NOT NULL,
    duration_minutes INTEGER NOT NULL,
    topic_note VARCHAR(500) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    voided_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS checkin_reactions (
    id SERIAL PRIMARY KEY,
    checkin_id INTEGER NOT NULL REFERENCES checkins(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reaction VARCHAR(20) NOT NULL,
    CONSTRAINT uq_checkin_user_reaction UNIQUE (checkin_id, user_id),
    CONSTRAINT check_valid_reaction CHECK (reaction IN ('clap', 'fire', 'muscle', 'star'))
);

CREATE TABLE IF NOT EXISTS rescue_credits (
    id SERIAL PRIMARY KEY,
    rescue_id INTEGER NOT NULL REFERENCES rescues(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    credit_minutes INTEGER NOT NULL DEFAULT 0,
    assist_points INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_rescue_credit_user UNIQUE (rescue_id, user_id),
    CONSTRAINT check_rescue_credit_values CHECK (credit_minutes >= 0 AND assist_points >= 0)
);

CREATE TABLE IF NOT EXISTS anomaly_flags (
    id SERIAL PRIMARY KEY,
    checkin_id INTEGER NOT NULL REFERENCES checkins(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reason VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    resolution_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_anomaly_checkin_reason UNIQUE (checkin_id, reason)
);

CREATE TABLE IF NOT EXISTS pod_streaks (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL UNIQUE REFERENCES pods(id) ON DELETE CASCADE,
    current_streak INTEGER NOT NULL DEFAULT 0,
    best_streak INTEGER NOT NULL DEFAULT 0,
    last_evaluated_week DATE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT check_current_streak_non_negative CHECK (current_streak >= 0),
    CONSTRAINT check_best_streak_non_negative CHECK (best_streak >= 0)
);

CREATE TABLE IF NOT EXISTS pod_streak_evaluations (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL REFERENCES pods(id) ON DELETE CASCADE,
    week_start DATE NOT NULL,
    active_member_count INTEGER NOT NULL,
    pledged_member_count INTEGER NOT NULL,
    successful BOOLEAN NOT NULL,
    streak_after_evaluation INTEGER NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_pod_week_evaluation UNIQUE (pod_id, week_start)
);

CREATE TABLE IF NOT EXISTS digests (
    id SERIAL PRIMARY KEY,
    week_key VARCHAR(12) NOT NULL,
    campus_id INTEGER REFERENCES campuses(id) ON DELETE CASCADE,
    payload JSONB NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_digest_week_campus
    ON digests (week_key, campus_id)
    WHERE campus_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_digest_week_org_null
    ON digests (week_key)
    WHERE campus_id IS NULL;

CREATE TABLE IF NOT EXISTS pod_meetings (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER REFERENCES pods(id) ON DELETE CASCADE,
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(120) NOT NULL,
    meet_link VARCHAR(500) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meeting_invites (
    id SERIAL PRIMARY KEY,
    meeting_id INTEGER NOT NULL REFERENCES pod_meetings(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    invitee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose VARCHAR(300) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meeting_messages (
    id SERIAL PRIMARY KEY,
    meeting_id INTEGER NOT NULL REFERENCES pod_meetings(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content VARCHAR(1000) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pod_messages (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL REFERENCES pods(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content VARCHAR(1000) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS general_messages (
    id SERIAL PRIMARY KEY,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content VARCHAR(1000) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
