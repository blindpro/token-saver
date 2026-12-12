from pathlib import Path

import pytest

from token_saver import db, store


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


# ---------------------------------------------------------------- record and find


def test_record_and_find_by_category(conn):
    fid, status = store.record_fact(conn, "build", "command", "npm run build")
    assert status == "saved"
    facts = store.find_facts(conn, category="build")
    assert [f.id for f in facts] == [fid]
    assert facts[0].value == "npm run build"
    assert facts[0].entity == "project"
    assert facts[0].source == "claude"


def test_recording_same_key_updates(conn):
    fid, _ = store.record_fact(conn, "test", "command", "pytest")
    fid2, status = store.record_fact(conn, "test", "command", "pytest -q")
    assert fid2 == fid
    assert status == "updated"
    assert store.find_facts(conn, category="test")[0].value == "pytest -q"


def test_recording_same_value_is_unchanged(conn):
    store.record_fact(conn, "test", "command", "pytest")
    _, status = store.record_fact(conn, "test", "command", "pytest")
    assert status == "unchanged"
    assert len(store.find_facts(conn, category="test")) == 1


def test_scanner_does_not_overwrite_claude(conn):
    store.record_fact(conn, "build", "package_manager", "pnpm", source="claude")
    store.record_fact(conn, "build", "package_manager", "npm", source="scanner")
    facts = store.find_facts(conn, category="build")
    assert [(f.source, f.value) for f in facts] == [("claude", "pnpm"), ("scanner", "npm")]


def test_user_ranks_above_claude(conn):
    store.record_fact(conn, "run", "command", "python main.py", source="claude")
    store.record_fact(conn, "run", "command", "python -m game", source="user")
    assert store.find_facts(conn, category="run")[0].source == "user"


def test_gotchas_keep_every_distinct_value(conn):
    store.record_fact(conn, "gotcha", "tests", "Integration tests need Docker running.")
    store.record_fact(conn, "gotcha", "tests", "Tests are flaky in parallel.")
    _, status = store.record_fact(conn, "gotcha", "x", "tests are flaky in parallel.")
    assert status == "unchanged"
    assert len(store.find_facts(conn, category="gotcha")) == 2


def test_facts_on_named_entity(conn):
    store.record_fact(conn, "run", "command", "uvicorn app:main", entity="api", entity_kind="service")
    store.record_fact(conn, "run", "command", "npm run dev", entity="web", entity_kind="service")
    facts = store.find_facts(conn, entity="api")
    assert [f.value for f in facts] == ["uvicorn app:main"]
    assert facts[0].entity_kind == "service"


def test_text_search(conn):
    store.record_fact(conn, "deploy", "target", "Fly.io via GitHub Actions deploy.yml")
    store.record_fact(conn, "build", "command", "npm run build")
    store.record_fact(conn, "gotcha", "db", "Run migrations before starting the server.")
    assert [f.key for f in store.find_facts(conn, query="deploy")] == ["target"]
    assert [f.key for f in store.find_facts(conn, query="migration")] == ["db"]


def test_text_search_survives_odd_characters(conn):
    store.record_fact(conn, "build", "command", "npm run build")
    assert store.find_facts(conn, query='"npm" AND -( OR') != []
    assert store.find_facts(conn, query="--- !!!") == []


def test_search_index_follows_updates_and_deletes(conn):
    fid, _ = store.record_fact(conn, "build", "command", "make all")
    store.record_fact(conn, "build", "command", "cargo build")
    assert store.find_facts(conn, query="make") == []
    assert store.find_facts(conn, query="cargo")[0].id == fid
    store.delete_fact(conn, fid)
    assert store.find_facts(conn, query="cargo") == []


def test_limit(conn):
    for i in range(5):
        store.record_fact(conn, "gotcha", f"g{i}", f"gotcha number {i}")
    assert len(store.find_facts(conn, category="gotcha", limit=3)) == 3


def test_count_by_category(conn):
    store.record_fact(conn, "build", "command", "make")
    store.record_fact(conn, "gotcha", "a", "one")
    store.record_fact(conn, "gotcha", "b", "two")
    assert store.count_facts_by_category(conn) == {"build": 1, "gotcha": 2}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"category": "nonsense", "key": "k", "value": "v"},
        {"category": "build", "key": "", "value": "v"},
        {"category": "build", "key": "k", "value": "  "},
        {"category": "build", "key": "k", "value": "v", "source": "robot"},
        {"category": "build", "key": "k", "value": "v", "confidence": 2.0},
        {"category": "build", "key": "k", "value": "v", "entity": " "},
    ],
)
def test_bad_input_is_rejected(conn, kwargs):
    with pytest.raises(ValueError):
        store.record_fact(conn, **kwargs)


# ---------------------------------------------------------------- staleness


def test_fact_goes_stale_when_source_file_changes(conn, tmp_path: Path):
    pkg = tmp_path / "package.json"
    pkg.write_text('{"scripts": {"build": "vite build"}}')
    fid, _ = store.record_fact(
        conn, "build", "command", "npm run build", source="scanner", source_file="package.json", root=tmp_path
    )
    assert store.get_fact(conn, fid, tmp_path).stale is False

    pkg.write_text('{"scripts": {"build": "tsc && vite build"}}')
    assert store.find_facts(conn, category="build", root=tmp_path)[0].stale is True

    pkg.unlink()
    assert store.get_fact(conn, fid, tmp_path).stale is True


def test_absolute_source_file_is_stored_relative(conn, tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
    fid, _ = store.record_fact(
        conn, "language", "primary", "Python", source_file=tmp_path / "pyproject.toml", root=tmp_path
    )
    assert store.get_fact(conn, fid).source_file == "pyproject.toml"


def test_fact_without_file_has_unknown_staleness(conn, tmp_path: Path):
    fid, _ = store.record_fact(conn, "gotcha", "x", "Something learned the hard way.")
    assert store.get_fact(conn, fid, tmp_path).stale is None


# ---------------------------------------------------------------- verify


def test_confirm_refreshes_fingerprint(conn, tmp_path: Path):
    f = tmp_path / "Makefile"
    f.write_text("all:\n\tgcc main.c\n")
    fid, _ = store.record_fact(conn, "build", "command", "make", source_file="Makefile", root=tmp_path)
    f.write_text("all:\n\tclang main.c\n")
    assert store.get_fact(conn, fid, tmp_path).stale is True

    fact = store.verify_fact(conn, fid, "confirmed", root=tmp_path)
    assert fact.stale is False
    assert fact.verified_at is not None
    assert fact.confidence >= 0.9


def test_wrong_with_correction(conn):
    fid, _ = store.record_fact(conn, "build", "command", "npm run build", source="scanner")
    fact = store.verify_fact(conn, fid, "wrong", correction="pnpm build")
    assert fact.value == "pnpm build"
    assert fact.source == "claude"
    assert store.find_facts(conn, query="pnpm")[0].id == fid


def test_wrong_without_correction_deletes(conn):
    fid, _ = store.record_fact(conn, "build", "command", "npm run build")
    assert store.verify_fact(conn, fid, "wrong") is None
    assert store.get_fact(conn, fid) is None


def test_verify_rejects_bad_input(conn):
    fid, _ = store.record_fact(conn, "build", "command", "make")
    with pytest.raises(ValueError):
        store.verify_fact(conn, fid, "maybe")
    with pytest.raises(ValueError):
        store.verify_fact(conn, 9999, "confirmed")


# ---------------------------------------------------------------- entities and links


def test_link_entities(conn):
    assert store.link_entities(conn, "api", "depends_on", "postgres", to_kind="external") == "saved"
    assert store.link_entities(conn, "api", "depends on", "postgres", note="via SQLAlchemy") == "updated"
    store.link_entities(conn, "project", "deploys_to", "fly.io", to_kind="external")

    links = store.get_links(conn, "api")
    assert len(links) == 1
    assert (links[0].relation, links[0].to_entity, links[0].note) == ("depends_on", "postgres", "via SQLAlchemy")
    assert len(store.get_links(conn)) == 2
    kinds = {r["name"]: r["kind"] for r in store.list_entities(conn)}
    assert kinds["postgres"] == "external"
    assert kinds["project"] == "project"


def test_deleting_entity_removes_its_facts_and_links(conn):
    store.record_fact(conn, "run", "command", "go run .", entity="worker")
    store.link_entities(conn, "worker", "depends_on", "redis")
    with conn:
        conn.execute("DELETE FROM entities WHERE name = 'worker'")
    assert store.find_facts(conn) == []
    assert store.find_facts(conn, query="go") == []
    assert store.get_links(conn) == []


def test_bad_entity_kind_is_rejected(conn):
    with pytest.raises(ValueError):
        store.get_or_create_entity(conn, "x", "spaceship")
