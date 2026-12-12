import os
import sys
from pathlib import Path

import pytest

mcp = pytest.importorskip("mcp")

from token_saver import server  # noqa: E402


@pytest.fixture
def project(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TOKEN_SAVER_ROOT", str(tmp_path))
    return tmp_path


def test_empty_overview_says_what_to_do(project):
    text = server.get_overview()
    assert "No facts stored" in text and "record_fact" in text


def test_record_then_overview_and_get(project):
    assert server.record_fact("build", "command", "npm run build").startswith("saved #")
    server.record_fact("gotcha", "docker", "Integration tests need Docker running.")
    server.record_fact("run", "command", "uvicorn app:main", entity="api", entity_kind="service")

    overview = server.get_overview()
    assert "build.command: npm run build (claude)" in overview
    assert "api run.command: uvicorn app:main" in overview
    assert "Docker" in overview

    assert "Docker" in server.get_facts(query="docker")
    assert server.get_facts(category="deploy") == "No matching facts."


def test_facts_persist_in_project_folder(project):
    server.record_fact("test", "command", "pytest -q")
    assert (project / ".token_saver" / "knowledge.db").exists()
    # A second, separate call opens the database fresh: like a new session.
    assert "pytest -q" in server.get_facts(category="test")


def test_stale_marker_and_verify(project):
    (project / "package.json").write_text('{"scripts": {"build": "vite build"}}')
    fid = int(server.record_fact("build", "command", "npm run build", source_file="package.json").split("#")[1])
    (project / "package.json").write_text('{"scripts": {"build": "tsc && vite build"}}')
    assert "POSSIBLY STALE" in server.get_facts(category="build")
    assert "verify_fact" in server.get_overview()

    line = server.verify_fact(fid, "confirmed")
    assert "POSSIBLY STALE" not in line and "verified today" in line
    assert server.verify_fact(fid, "wrong") == f"deleted #{fid}"


def test_from_user_ranks_first(project):
    server.record_fact("run", "command", "python main.py")
    server.record_fact("run", "command", "python -m game", from_user=True)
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
            assert names == {"get_overview", "get_facts", "record_fact", "verify_fact", "link_entities"}
            await client.call_tool("record_fact", {"category": "build", "key": "command", "value": "cargo build"})
            result = await client.call_tool("get_overview", {})
            return result.content[0].text, tools

    text, tools = anyio.run(run)
    assert "cargo build" in text
    # Report how big the tool definitions are, since they cost tokens every request.
    size = sum(len(t.model_dump_json(exclude_none=True)) for t in tools.tools)
    print(f"\ntool definitions: {size} characters, roughly {size // 4} tokens")
