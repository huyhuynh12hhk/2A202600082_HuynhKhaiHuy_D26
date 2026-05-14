import sqlite3
import os

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS students (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT    NOT NULL,
    email   TEXT    UNIQUE NOT NULL,
    cohort  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS courses (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    title   TEXT    NOT NULL,
    credits INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS enrollments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    course_id  INTEGER NOT NULL REFERENCES courses(id),
    score      REAL,
    grade      TEXT
);
"""

SEED_SQL = """
INSERT OR IGNORE INTO students (name, email, cohort) VALUES
    ('Alice Chen',    'alice@example.com',   'A1'),
    ('Bob Martinez',  'bob@example.com',     'A1'),
    ('Carol Singh',   'carol@example.com',   'A2'),
    ('David Kim',     'david@example.com',   'A2'),
    ('Eva Johansson', 'eva@example.com',     'A1'),
    ('Frank Osei',    'frank@example.com',   'A2');

INSERT OR IGNORE INTO courses (title, credits) VALUES
    ('Intro to AI',        3),
    ('Data Engineering',   4),
    ('MLOps Fundamentals', 3);

INSERT OR IGNORE INTO enrollments (student_id, course_id, score, grade) VALUES
    (1, 1, 92.5, 'A'),
    (1, 2, 85.0, 'B'),
    (2, 1, 78.0, 'C'),
    (2, 3, 88.5, 'B'),
    (3, 2, 95.0, 'A'),
    (3, 3, 91.0, 'A'),
    (4, 1, 70.0, 'C'),
    (4, 2, 82.0, 'B'),
    (5, 1, 97.0, 'A'),
    (6, 3, 65.5, 'D');
"""


def create_database(db_path: str = None) -> str:
    if db_path is None:
        db_path = os.path.join(os.path.dirname(__file__), "lab.db")

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.executescript(SEED_SQL)
        conn.commit()
    finally:
        conn.close()

    return db_path


if __name__ == "__main__":
    path = create_database()
    print(f"Database initialized at: {path}")
