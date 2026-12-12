from pathlib import Path

import pytest

from token_saver import db


def test_memory_db_has_current_schema():
    conn = db.connect(":memory:")
    assert db.schema_version(conn) == db.SCHEMA_VERSION
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"entities", "facts", "links", "file_hashes", "meta", "facts_search"} <= tables


def test_migrate_is_idempotent(tmp_path: Path):
    path = tmp_path / "k.db"
    db.connect(path).close()
    conn = db.connect(path)  # second open must not re-run migrations
    assert db.schema_version(conn) == db.SCHEMA_VERSION


def test_newer_schema_is_refused(tmp_path: Path):
    path = tmp_path / "k.db"
    conn = db.connect(path)
    conn.execute("UPDATE meta SET value = '999' WHERE key = 'schema_version'")
    conn.commit()
    conn.close()
    with pytest.raises(RuntimeError):
        db.connect(path)


def test_open_project_db_creates_folder_and_gitignore(tmp_path: Path):
    conn = db.open_project_db(tmp_path)
    conn.close()
    folder = tmp_path / ".token_saver"
    assert (folder / "knowledge.db").exists()
    assert (folder / ".gitignore").read_text().strip().endswith("*")


def test_find_project_root(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    nested = tmp_path / "src" / "deep"
    nested.mkdir(parents=True)
    assert db.find_project_root(nested) == tmp_path.resolve()


def test_find_project_root_without_git_uses_start(tmp_path: Path):
    folder = tmp_path / "plain"
    folder.mkdir()
    # tmp_path itself might sit under a git repo on some machines, so only
    # check that we get a folder at or above the start.
    root = db.find_project_root(folder)
    assert folder.resolve() == root or root in folder.resolve().parents
