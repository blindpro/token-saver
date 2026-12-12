"""The Token Saver MCP server.

Run with:  python -m token_saver.server
Claude Code starts it over stdio. The project is the git root above the
folder it is started in, or TOKEN_SAVER_ROOT when that is set.

Tool names, docstrings and parameters are sent to Claude on every request,
so keep them short.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

from . import cli, db, render, scanner, store

Category = Literal[
    "overview", "language", "build", "test", "run",
    "deploy", "dependency", "convention", "gotcha", "location",
]
EntityKind = Literal["project", "system", "module", "service", "command", "file", "external", "environment"]

INSTRUCTIONS = (
    "Stores facts about this project from earlier sessions. Its overview is normally shown "
    "at session start; if not, call get_overview before exploring. Use stored facts directly "
    "unless marked POSSIBLY STALE. Save lasting discoveries with record_facts in one call, "
    "alongside other tool calls, and only what you already learned: never read more to save."
)


class NewFact(BaseModel):
    category: Category
    key: str
    value: str
    entity: str = store.PROJECT_ENTITY
    entity_kind: EntityKind | None = None
    source_file: str | None = None


project_root = cli.project_root


@contextmanager
def _open():
    # A fresh connection per call: tool calls may run on worker threads, and
    # opening SQLite is cheap.
    root = project_root()
    conn = db.open_project_db(root)
    try:
        yield conn, root
    finally:
        conn.close()


# ---------------------------------------------------------------- tools
# Plain functions, so tests can call them directly; registered below.


def get_overview() -> str:
    """Short summary of the project: language, build, test, run, deploy, gotchas."""
    with _open() as (conn, root):
        return render.overview(conn, root)


def get_facts(
    category: Category | None = None,
    entity: str | None = None,
    query: str | None = None,
    limit: int = 10,
) -> str:
    """Look up systems (files + how they work) and facts by category, entity, and/or words."""
    with _open() as (conn, root):
        return render.lookup(conn, root, category=category, entity=entity, query=query,
                             limit=min(limit, 50))


def record_facts(facts: list[NewFact], from_user: bool = False) -> str:
    """Save lasting facts, one short sentence each. Same entity+category+key replaces the
    old value. source_file: file it came from, for staleness. from_user: user stated it."""
    results = []
    with _open() as (conn, root):
        for f in facts:
            try:
                fid, status = store.record_fact(
                    conn, f.category, f.key, f.value,
                    entity=f.entity, entity_kind=f.entity_kind,
                    source="user" if from_user else "claude",
                    source_file=f.source_file, root=root,
                )
                results.append(f"{status} #{fid}")
            except ValueError as e:
                results.append(f"error ({f.key}): {e}")
    return ", ".join(results) or "nothing to save"


def verify_fact(
    fact_id: int, outcome: Literal["confirmed", "wrong"], correction: str | None = None
) -> str:
    """Confirm a fact after it proved true, or mark it wrong (with correction, else deleted)."""
    with _open() as (conn, root):
        fact = store.verify_fact(conn, fact_id, outcome, correction, root=root)
        return render.fact_line(fact) if fact else f"deleted #{fact_id}"


def link_entities(from_entity: str, relation: str, to_entity: str, note: str | None = None) -> str:
    """Record a relationship, e.g. api depends_on postgres, project deploys_to fly.io."""
    with _open() as (conn, _root):
        return store.link_entities(conn, from_entity, relation, to_entity, note)


def record_system(name: str, summary: str, files: list[str] | None = None) -> str:
    """Save a system (feature area, e.g. match, inventory): its key functions and what each
    does, plus its files. Save only what you already learned; never read more to save."""
    with _open() as (conn, root):
        return store.set_system(conn, name, summary, files, root) + f" system {name}"


def rescan() -> str:
    """Re-detect basic facts (language, build, test, deploy) from project files."""
    with _open() as (conn, root):
        counts = scanner.scan(conn, root)
        return ", ".join(f"{n} {k}" for k, n in counts.items())


TOOLS = [get_overview, get_facts, record_facts, record_system, verify_fact, link_entities, rescan]


def build_server() -> MCPServer:
    server = MCPServer("token-saver", instructions=INSTRUCTIONS)
    for fn in TOOLS:
        # structured_output=False: plain text only, no duplicate JSON copy.
        server.tool(structured_output=False)(fn)
    return server


def main() -> None:
    build_server().run("stdio")


if __name__ == "__main__":
    main()
