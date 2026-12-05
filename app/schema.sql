PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE,
 full_name TEXT NOT NULL, password_hash TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('admin','teacher'))
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 expires_at REAL NOT NULL, csrf_token TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS groups (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS students (
 id INTEGER PRIMARY KEY, full_name TEXT NOT NULL,
 record_book TEXT NOT NULL UNIQUE, group_id INTEGER NOT NULL REFERENCES groups(id)
);
CREATE TABLE IF NOT EXISTS subjects (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL,
 semester INTEGER NOT NULL CHECK(semester BETWEEN 1 AND 12),
 group_id INTEGER NOT NULL REFERENCES groups(id),
 teacher_id INTEGER NOT NULL REFERENCES users(id),
 UNIQUE(name, semester, group_id)
);
CREATE TABLE IF NOT EXISTS enrollments (
 id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id),
 subject_id INTEGER NOT NULL REFERENCES subjects(id), UNIQUE(student_id,subject_id)
);
CREATE TABLE IF NOT EXISTS grades (
 id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL REFERENCES enrollments(id),
 assessment TEXT NOT NULL CHECK(assessment IN ('exam','test','coursework')),
 value INTEGER NOT NULL CHECK(value BETWEEN 2 AND 5),
 attempt INTEGER NOT NULL CHECK(attempt BETWEEN 1 AND 3),
 graded_on TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '',
 author_id INTEGER NOT NULL REFERENCES users(id),
 UNIQUE(enrollment_id,assessment,attempt)
);
CREATE INDEX IF NOT EXISTS idx_students_group ON students(group_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_subject ON enrollments(subject_id);
