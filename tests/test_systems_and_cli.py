from pathlib import Path

import pytest

from token_saver import cli, db, render, store


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def test_system_roundtrip_and_missing_files(conn, tmp_path: Path):
    (tmp_path / "match.js").write_text("a")
    (tmp_path / "queue.js").write_text("b")
    assert store.set_system(conn, "match", "Pairs players by rating.", ["match.js", "queue.js"], tmp_path) == "saved"
    assert store.set_system(conn, "match", None, ["queue.js"], tmp_path) == "updated"
    s = store.get_system(conn, "match", tmp_path)
    assert s.summary == "Pairs players by rating." and sorted(s.files) == ["match.js", "queue.js"]
    assert s.missing == []

    (tmp_path / "match.js").write_text("edited")  # edits do not make a system stale
    assert store.get_system(conn, "match", tmp_path).missing == []
    (tmp_path / "queue.js").unlink()
    assert store.get_system(conn, "match", tmp_path).missing == ["queue.js"]
    assert "queue.js (MISSING)" in render.lookup(conn, tmp_path, query="match")


def test_find_entities_ranks_by_name(conn):
    store.set_system(conn, "match", "Pairs players.")
    store.set_system(conn, "lobby", "Waiting room before a match starts.")
    store.set_system(conn, "inventory", "Items the player carries.")
    assert store.find_entities(conn, "how does the match system work") == ["match", "lobby"]
    assert store.find_entities(conn, "player items") == ["inventory", "match"]
    assert store.find_entities(conn, "") == []


def test_overview_lists_systems(conn, tmp_path):
    store.set_system(conn, "combat", "Turn-based fights.")
    assert "systems (look up for files and how they work): combat" in render.overview(conn, tmp_path)


def test_lookup_entity_shows_facts(conn, tmp_path):
    store.set_system(conn, "combat", "Turn-based fights.")
    store.record_fact(conn, "gotcha", "rng", "Battles use a seeded RNG; tests rely on seed 1.", entity="combat")
    out = render.lookup(conn, tmp_path, entity="combat")
    assert out.startswith("system combat: Turn-based fights.") and "seeded RNG" in out


def test_cli_end_to_end(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("TOKEN_SAVER_ROOT", str(tmp_path))
    (tmp_path / "go.mod").write_text("module x")
    (tmp_path / "match.go").write_text("package x")

    assert cli.run(["add", "test", "command", "go test ./...", "-f", "go.mod"]).startswith("saved #")
    assert cli.run(["system", "match", "Pairs players by rating.", "match.go"]) == "saved system match"
    assert "system match: Pairs players by rating." in cli.run(["find", "match", "system"])
    assert "go test ./..." in cli.run(["find", "-c", "test"])
    assert "saved" in cli.run(["scan"])
    assert "systems" in cli.run(["overview"])
    fid = cli.run(["add", "gotcha", "x", "Something odd."]).split("#")[1]
    assert cli.run(["verify", fid, "wrong"]) == f"deleted #{fid}"

    with pytest.raises(SystemExit):
        cli.main(["add", "test", "command", " "])
    assert "error:" in capsys.readouterr().err


def test_cli_as_module(tmp_path: Path):
    import os, subprocess, sys
    src = str(Path(__file__).resolve().parents[1] / "src")
    env = {**os.environ, "PYTHONPATH": src, "TOKEN_SAVER_ROOT": str(tmp_path)}
    out = subprocess.run([sys.executable, "-m", "token_saver", "add", "run", "command", "go run ."],
                         env=env, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.startswith("saved #")
