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


def test_candidate_names():
    from token_saver import symbols
    assert symbols.candidate_names("store_transact handles buy; logEntry writes; the main loop") == ["store_transact", "logEntry"]


def test_definitions_across_languages(tmp_path: Path):
    from token_saver import symbols
    (tmp_path / "server.nvgt").write_text(
        "// store_transact is called below\n"
        "void tick() {\n  store_transact(1, \"x\", 2);\n}\n"
        "bool store_transact(int p, string item, int amount)\n{\n  return true;\n}\n")
    (tmp_path / "a.py").write_text("x = 1\n\nasync def load_rooms(path):\n    pass\n")
    (tmp_path / "b.js").write_text("const x = 1;\nexport function startMatch(a) {}\nconst endMatch = (a) => a;\n")
    defs = symbols.find_definitions(tmp_path, ["server.nvgt", "a.py", "b.js"],
                                    ["store_transact", "load_rooms", "startMatch", "endMatch", "missing_fn"])
    assert defs == [("store_transact", "server.nvgt", 5), ("load_rooms", "a.py", 3),
                    ("startMatch", "b.js", 2), ("endMatch", "b.js", 3)]


def test_lookup_shows_current_lines(conn, tmp_path: Path):
    (tmp_path / "store.nvgt").write_text("int a;\nvoid store_transact(int p)\n{\n}\n")
    store.set_system(conn, "store", "store_transact does buying and selling.", ["store.nvgt"], tmp_path)
    assert "store_transact store.nvgt:2" in render.lookup(conn, tmp_path, query="store")
    (tmp_path / "store.nvgt").write_text("int a;\nint b;\nint c;\nvoid store_transact(int p)\n{\n}\n")
    assert "store_transact store.nvgt:4" in render.lookup(conn, tmp_path, query="store")


def test_system_files_are_not_counted_as_facts(conn, tmp_path: Path):
    store.set_system(conn, "combat", "attack() in fight.py", ["fight.py", "items.py"], root=tmp_path)
    store.record_fact(conn, "gotcha", "dice", "damage is rolled twice", entity="combat")
    assert store.count_facts_by_category(conn) == {"gotcha": 1}
    assert sorted(store.get_system(conn, "combat", tmp_path).files) == ["fight.py", "items.py"]


def test_overview_says_when_no_systems(conn, tmp_path: Path):
    store.record_fact(conn, "build", "command", "make")
    assert "none saved yet" in render.overview(conn, tmp_path)


def test_hook_rules_out_syntax_only_quick_checks():
    from token_saver import hook
    assert "Never save a syntax-only check" in hook.usage("token-saver")
    assert "more than about a minute" in hook.usage("token-saver")
    assert "never after it" in hook.usage("token-saver")


def test_hook_mentions_project_claude_md(tmp_path: Path, monkeypatch):
    from token_saver import hook
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n")
    monkeypatch.setenv("TOKEN_SAVER_ROOT", str(tmp_path))
    assert "own CLAUDE.md" not in hook.session_context(tmp_path)
    (tmp_path / "CLAUDE.md").write_text("Run make.\n")
    assert "own CLAUDE.md" in hook.session_context(tmp_path)


def test_cpp_method_defined_outside_its_class(tmp_path: Path):
    from token_saver import symbols
    (tmp_path / "pack.cpp").write_text("#include <x>\nbool pack::open_file(const std::string& f) {\n}\n")
    assert symbols.find_definitions(tmp_path, ["pack.cpp"], ["open_file"]) == [("open_file", "pack.cpp", 2)]


def test_lookup_points_at_functions_the_summary_did_not_name(conn, tmp_path: Path):
    (tmp_path / "bundling.cpp").write_text(
        "class bundler {\n"
        "\tvoid prepare(const Path& p) {\n\t}\n"
        "\tvoid copy_shared_libraries(const Path& libpath) {\n\t}\n"
        "\tvoid finalize() {\n\t\tcopy_shared_libraries(Path(\"lib\"));\n\t}\n"
        "};\n")
    store.set_system(conn, "compile executable", "prepare and finalize in bundling.cpp build the game.",
                     ["bundling.cpp"], tmp_path)
    out = render.lookup(conn, tmp_path, query="compile executable copy libraries")
    assert "other functions matching your words (current): copy_shared_libraries bundling.cpp:4" in out
    assert "finalize bundling.cpp" not in out.split("other functions")[1]


def test_find_matches_word_stems_and_file_names(conn, tmp_path: Path):
    store.set_system(conn, "compile executable", "CompileExecutable writes bytecode to a stub.",
                     ["src/bundling.cpp"], tmp_path)
    store.set_system(conn, "audio", "Plays sounds.", ["src/sound.cpp"], tmp_path)
    assert store.find_entities(conn, "bundler libraries") == ["compile executable"]
