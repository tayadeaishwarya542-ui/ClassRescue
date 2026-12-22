-- ClassRescue PostgreSQL Schema Migration (v1.0.0)
-- Run against a fresh PostgreSQL database:
--   psql "$DATABASE_URL" -f backend/migrations/001_initial_postgresql.sql
-- Alternatively, SQLAlchemy creates tables automatically on backend startup
-- when DATABASE_URL is configured to PostgreSQL.

CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS colleges (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    code VARCHAR(50) NOT NULL UNIQUE,
    department VARCHAR(150) DEFAULT 'Computer Engineering',
    city VARCHAR(100) DEFAULT 'Pune',
    time_slots JSONB NOT NULL DEFAULT '[]'::jsonb,
    working_days JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at TIMESTAMPTZ,
    reset_token VARCHAR(255),
    reset_token_expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_jti VARCHAR(128) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS faculty (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(255),
    department VARCHAR(150) DEFAULT 'Computer Engineering',
    subject_expertise JSONB NOT NULL DEFAULT '[]'::jsonb,
    availability JSONB NOT NULL DEFAULT '[]'::jsonb,
    notes TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_faculty_college_name UNIQUE (college_id, name)
);

CREATE TABLE IF NOT EXISTS classes (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    name VARCHAR(80) NOT NULL,
    year VARCHAR(40) NOT NULL DEFAULT 'SY',
    division VARCHAR(20) NOT NULL DEFAULT 'A',
    department VARCHAR(150) DEFAULT 'Computer Engineering',
    student_count INTEGER NOT NULL DEFAULT 60,
    group_info VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_class_college_name UNIQUE (college_id, name)
);

CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    roll_number VARCHAR(50),
    email VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rooms (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    room_number VARCHAR(80) NOT NULL,
    room_type VARCHAR(40) NOT NULL DEFAULT 'classroom',
    capacity INTEGER NOT NULL DEFAULT 60,
    availability JSONB NOT NULL DEFAULT '[]'::jsonb,
    equipment JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_room_college_number UNIQUE (college_id, room_number)
);

CREATE TABLE IF NOT EXISTS subjects (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    code VARCHAR(50) NOT NULL,
    required_expertise VARCHAR(150),
    subject_type VARCHAR(30) NOT NULL DEFAULT 'theory',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_subject_college_code UNIQUE (college_id, code)
);

CREATE TABLE IF NOT EXISTS disruptions (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    reported_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    raw_message TEXT NOT NULL,
    parsed_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    parser_source VARCHAR(40) NOT NULL DEFAULT 'fallback_nlp',
    resource_type VARCHAR(30),
    resource_name VARCHAR(150),
    unavailable_from VARCHAR(10),
    unavailable_until VARCHAR(10),
    target_date VARCHAR(20),
    day_of_week VARCHAR(20),
    reason TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    clarification_question TEXT,
    summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS timetable (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    day_of_week VARCHAR(20) NOT NULL DEFAULT 'Monday',
    schedule_date VARCHAR(20),
    start_time VARCHAR(10) NOT NULL,
    end_time VARCHAR(10) NOT NULL,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    faculty_id INTEGER NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
    room_id INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    status VARCHAR(30) NOT NULL DEFAULT 'original',
    change_note TEXT,
    original_snapshot JSONB,
    last_disruption_id INTEGER REFERENCES disruptions(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_timetable_college_day_time ON timetable (college_id, day_of_week, start_time);

CREATE TABLE IF NOT EXISTS rescheduling_suggestions (
    id SERIAL PRIMARY KEY,
    disruption_id INTEGER NOT NULL REFERENCES disruptions(id) ON DELETE CASCADE,
    timetable_entry_id INTEGER NOT NULL REFERENCES timetable(id) ON DELETE CASCADE,
    action_type VARCHAR(40) NOT NULL,
    is_valid BOOLEAN NOT NULL DEFAULT FALSE,
    proposed_faculty_id INTEGER REFERENCES faculty(id) ON DELETE SET NULL,
    proposed_room_id INTEGER REFERENCES rooms(id) ON DELETE SET NULL,
    proposed_start_time VARCHAR(10),
    proposed_end_time VARCHAR(10),
    previous_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    proposed_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    explanation TEXT NOT NULL,
    validation_report JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS timetable_change_history (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    batch_id VARCHAR(64) NOT NULL,
    timetable_entry_id INTEGER REFERENCES timetable(id) ON DELETE SET NULL,
    disruption_id INTEGER REFERENCES disruptions(id) ON DELETE SET NULL,
    applied_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(50) NOT NULL,
    previous_values JSONB,
    updated_values JSONB,
    note TEXT,
    is_undone BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
    disruption_id INTEGER REFERENCES disruptions(id) ON DELETE SET NULL,
    timetable_entry_id INTEGER REFERENCES timetable(id) ON DELETE SET NULL,
    class_name VARCHAR(80) NOT NULL,
    subject_name VARCHAR(150) NOT NULL,
    original_faculty VARCHAR(150),
    new_faculty VARCHAR(150),
    original_room VARCHAR(80),
    new_room VARCHAR(80),
    original_time VARCHAR(40),
    new_time VARCHAR(40),
    schedule_date VARCHAR(30),
    reason TEXT,
    notice_text TEXT NOT NULL,
    delivery_status VARCHAR(30) NOT NULL DEFAULT 'draft',
    delivery_channel VARCHAR(30) NOT NULL DEFAULT 'manual_copy',
    delivery_note TEXT,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    college_id INTEGER REFERENCES colleges(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    user_email VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(60),
    entity_id VARCHAR(60),
    previous_values JSONB,
    updated_values JSONB,
    details TEXT,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_audit_logs_college_created ON audit_logs (college_id, created_at DESC);

