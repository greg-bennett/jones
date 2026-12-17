"""SQLite connection and schema migrations.

Migrations are an ordered list. SQLite's user_version records how many have
run, so later releases append to the list and existing data is kept.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS = [
    # 1: accounts, opportunities, requests (v0.1)
    """
    CREATE TABLE accounts (
        id    INTEGER PRIMARY KEY,
        owner TEXT NOT NULL DEFAULT 'me',
        name  TEXT NOT NULL,
        UNIQUE (owner, name)
    );

    CREATE TABLE opportunities (
        id         INTEGER PRIMARY KEY,
        owner      TEXT NOT NULL DEFAULT 'me',
        account_id INTEGER NOT NULL REFERENCES accounts(id),
        name       TEXT NOT NULL,
        ae         TEXT NOT NULL DEFAULT '',
        stage      TEXT NOT NULL DEFAULT 'Qualify',
        value      INTEGER NOT NULL DEFAULT 0,
        close_date TEXT,
        tech_win   TEXT NOT NULL DEFAULT 'Not started',
        next_step  TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE requests (
        id             INTEGER PRIMARY KEY,
        owner          TEXT NOT NULL DEFAULT 'me',
        opportunity_id INTEGER REFERENCES opportunities(id) ON DELETE SET NULL,
        title          TEXT NOT NULL,
        type           TEXT NOT NULL DEFAULT 'Other',
        status         TEXT NOT NULL DEFAULT 'New',
        priority       TEXT NOT NULL DEFAULT 'Medium',
        due_date       TEXT,
        notes          TEXT NOT NULL DEFAULT '',
        created_at     TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    # 2: users and roles (groundwork, switched off). Existing rows belong to 'me'.
    """
    CREATE TABLE users (
        id         INTEGER PRIMARY KEY,
        username   TEXT NOT NULL UNIQUE,
        name       TEXT NOT NULL,
        role       TEXT NOT NULL,
        active     INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    INSERT INTO users (username, name, role) VALUES ('me', 'Me', 'admin');
    """,
    # 3: free-text details of the overall project
    """
    ALTER TABLE opportunities ADD COLUMN description TEXT NOT NULL DEFAULT '';
    """,
]


def db_path() -> Path:
    return Path(os.environ.get("DATA_DIR", "data")) / "jones.db"


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def migrate() -> bool:
    """Apply pending migrations. Returns True if the database was brand new."""
    with connect() as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            conn.executescript(
                f"BEGIN;\n{script}\nPRAGMA user_version = {number};\nCOMMIT;"
            )
        return version == 0
