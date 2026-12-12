import os
import sys
from pathlib import Path

import pytest

mcp = pytest.importorskip("mcp")

from token_saver import server  # noqa: E402


def rec(category, key, value, from_user=False, **kw):
    return server.record_facts([server.NewFact(category=category, key=key, value=value, **kw)], from_user)


@pytest.fixture
def project(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TOKEN_SAVER_ROOT", str(tmp_path))
    return tmp_path


def test_empty_overview_says_what_to_do(project):
    text = server.get_overview()
    assert "No facts stored" in text and "record_facts" in text


def test_record_then_overview_and_get(project):
    assert rec("build", "command", "npm run build").startswith("saved #")
    rec("gotcha", "docker", "Integration tests need Docker running.")
    rec("run", "command", "uvicorn app:main", entity="api", entity_kind="service")

    overview = server.get_overview()
    assert "build.command: npm run build (claude)" in overview
    assert "api run.command: uvicorn app:main" in overview
    assert "Docker" in overview

    assert "Docker" in server.get_facts(query="docker")
    assert server.get_facts(category="deploy") == "No matching facts."


def test_facts_persist_in_project_folder(project):
    rec("test", "command", "pytest -q")
    assert (project / ".token_saver" / "knowledge.db").exists()
    # A second, separate call opens the database fresh: like a new session.
    assert "pytest -q" in server.get_facts(category="test")


def test_stale_marker_and_verify(project):
    (project / "package.json").write_text('{"scripts": {"build": "vite build"}}')
    fid = int(rec("build", "command", "npm run build", source_file="package.json").split("#")[1])
    (project / "package.json").write_text('{"scripts": {"build": "tsc && vite build"}}')
    assert "POSSIBLY STALE" in server.get_facts(category="build")
    assert "Stale facts" in server.get_overview()

    line = server.verify_fact(fid, "confirmed")
    assert "POSSIBLY STALE" not in line and "verified today" in line
    assert server.verify_fact(fid, "wrong") == f"deleted #{fid}"


def test_from_user_ranks_first(project):
    rec("run", "command", "python main.py")
    rec("run", "command", "python -m game", from_user=True)
    first = server.get_facts(category="run").splitlines()[0]
    assert "python -m game (user)" in first


def test_link(project):
    assert server.link_entities("api", "depends_on", "postgres") == "saved"
    assert "link: api depends_on postgres" in server.get_overview()


def test_real_server_over_stdio(project):
    """Start the server as Claude Code would and call it over MCP."""
    import anyio
    from mcp import Client, StdioServerParameters

    src = str(Path(__file__).resolve().parents[1] / "src")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "token_saver.server"],
        env={**os.environ, "PYTHONPATH": src, "TOKEN_SAVER_ROOT": str(project)},
    )

    async def run():
        async with Client(params) as client:
            tools = await client.list_tools()
            names = {t.name for t in tools.tools}
            assert names == {"get_overview", "get_facts", "record_facts", "record_system",
                             "verify_fact", "link_entities", "rescan"}
            await client.call_tool("record_facts", {"facts": [
                {"category": "build", "key": "command", "value": "cargo build"},
                {"category": "gotcha", "key": "env", "value": "Needs RUST_LOG set.", "source_file": "Cargo.toml"},
            ]})
            result = await client.call_tool("get_overview", {})
            return result.content[0].text, tools

    text, tools = anyio.run(run)
    assert "cargo build" in text
    # Report how big the tool definitions are, since they cost tokens every request.
    size = sum(len(t.model_dump_json(exclude_none=True)) for t in tools.tools)
    print(f"\ntool definitions: {size} characters, roughly {size // 4} tokens")


def test_batch_reports_each_and_survives_bad_items(project):
    out = server.record_facts([
        server.NewFact(category="build", key="command", value="make"),
        server.NewFact(category="test", key="command", value=" "),
        server.NewFact(category="build", key="command", value="make all"),
    ])
    parts = out.split(", ")
    assert parts[0].startswith("saved #") and parts[1].startswith("error (command)")
    assert parts[2].startswith("updated #")


def test_hook_stays_silent_outside_a_project(project):
    from token_saver import hook
    assert hook.session_context(project) == ""
    assert not (project / ".token_saver").exists()


def test_hook_scans_a_new_project(project):
    from token_saver import hook
    (project / "package.json").write_text('{"scripts": {"test": "vitest"}, "devDependencies": {"vitest": "1"}}')
    text = hook.session_context(project)
    assert "npm test (vitest)" in text and "find WORDS" in text


def test_system_via_mcp_and_lookup(project):
    (project / "src").mkdir()
    (project / "src" / "match.js").write_text("// match")
    assert server.record_system("match", "Pairs players by rating; queue in match.js.", ["src/match.js"]) == "saved system match"
    out = server.get_facts(query="how does the match system work")
    assert out.startswith("system match: Pairs players") and "src/match.js" in out


def test_hook_prints_overview(project, monkeypatch, capsys):
    import io, json
    from token_saver import hook
    rec("test", "command", "pytest -q")
    (project / ".git").mkdir()
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"cwd": str(project), "source": "startup"})))
    hook.main()
    out = capsys.readouterr().out
    assert out.startswith("Token Saver.") and "pytest -q" in out and "Use them directly" in out
