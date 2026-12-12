"""Opening the knowledge database and keeping its schema up to date.

Each project gets one SQLite file at <project root>/.token_saver/knowledge.db.
The schema is applied as a list of numbered migrations, so later versions of
Token Saver can upgrade an existing database without losing its facts.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_DIR_NAME = ".token_saver"
DB_FILE_NAME = "knowledge.db"

# Each entry upgrades the schema by one version. Never edit an entry once it
# has shipped: add a new one instead.
MIGRATIONS: list[str] = [
    # Version 1: the initial schema described in docs/data-model.md.
    """
    CREATE TABLE entities (
      id INTEGER PRIMARY KEY,
      kind TEXT NOT NULL,
      name TEXT NOT NULL UNIQUE,
      summary TEXT,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE facts (
      id INTEGER PRIMARY KEY,
      entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
      category TEXT NOT NULL,
      key TEXT NOT NULL,
      value TEXT NOT NULL,
      source TEXT NOT NULL CHECK (source IN ('scanner', 'claude', 'user')),
      confidence REAL NOT NULL DEFAULT 0.7,
      source_file TEXT,
      source_hash TEXT,
      verified_at TEXT,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE INDEX facts_by_category ON facts (category);
    CREATE INDEX facts_by_entity ON facts (entity_id);

    CREATE TABLE links (
      id INTEGER PRIMARY KEY,
      from_entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
      to_entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
      relation TEXT NOT NULL,
      note TEXT,
      UNIQUE (from_entity_id, to_entity_id, relation)
    );

    CREATE TABLE file_hashes (
      path TEXT PRIMARY KEY,
      hash TEXT NOT NULL,
      scanned_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE VIRTUAL TABLE facts_search USING fts5 (
      category, key, value, content='facts', content_rowid='id'
    );

    CREATE TRIGGER facts_after_insert AFTER INSERT ON facts BEGIN
      INSERT INTO facts_search (rowid, category, key, value)
      VALUES (new.id, new.category, new.key, new.value);
    END;

    CREATE TRIGGER facts_after_delete AFTER DELETE ON facts BEGIN
      INSERT INTO facts_search (facts_search, rowid, category, key, value)
      VALUES ('delete', old.id, old.category, old.key, old.value);
    END;

    CREATE TRIGGER facts_after_update AFTER UPDATE ON facts BEGIN
      INSERT INTO facts_search (facts_search, rowid, category, key, value)
      VALUES ('delete', old.id, old.category, old.key, old.value);
      INSERT INTO facts_search (rowid, category, key, value)
      VALUES (new.id, new.category, new.key, new.value);
    END;

    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
]

SCHEMA_VERSION = len(MIGRATIONS)


def find_project_root(start: str | Path) -> Path:
    """Return the nearest folder at or above start that contains .git.

    Falls back to start itself when no .git folder is found, so a project
    that is not a git repository still gets its own database.
    """
    start = Path(start).resolve()
    for folder in (start, *start.parents):
        if (folder / ".git").exists():
            return folder
    return start


def db_path_for(root: str | Path) -> Path:
    return Path(root) / DB_DIR_NAME / DB_FILE_NAME


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (creating if needed) a knowledge database and bring it up to date.

    Pass ":memory:" for a throwaway database, which is handy in tests.
    """
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(path) != ":memory:":
        # Lets two Claude sessions in the same project read while one writes.
        conn.execute("PRAGMA journal_mode = WAL")
    migrate(conn)
    return conn


def open_project_db(root: str | Path) -> sqlite3.Connection:
    """Open the database for the project at root.

    Also drops a .gitignore inside the .token_saver folder that ignores
    everything, so the database is never committed even if the project's own
    .gitignore does not mention it.
    """
    path = db_path_for(root)
    conn = connect(path)
    ignore = path.parent / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Token Saver's local database. Never commit it.\n*\n")
    return conn


def schema_version(conn: sqlite3.Connection) -> int:
    has_meta = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'"
    ).fetchone()
    if not has_meta:
        return 0
    row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return int(row["value"]) if row else 0


def migrate(conn: sqlite3.Connection) -> None:
    current = schema_version(conn)
    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema version {current} is newer than this Token Saver "
            f"supports ({SCHEMA_VERSION}). Upgrade Token Saver."
        )
    for version in range(current + 1, SCHEMA_VERSION + 1):
        conn.executescript(
            "BEGIN;\n"
            + MIGRATIONS[version - 1]
            + "\nINSERT INTO meta (key, value) VALUES ('schema_version', '"
            + str(version)
            + "') ON CONFLICT (key) DO UPDATE SET value = excluded.value;\nCOMMIT;"
        )
