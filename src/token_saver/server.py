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

from . import db, render, store

Category = Literal[
    "overview", "language", "build", "test", "run",
    "deploy", "dependency", "convention", "gotcha", "location",
]
EntityKind = Literal["project", "module", "service", "command", "file", "external", "environment"]

INSTRUCTIONS = (
    "Stores facts about this project from earlier sessions. Its overview is normally shown "
    "at session start; if not, call get_overview before exploring. Use stored facts directly "
    "unless marked POSSIBLY STALE. Save lasting discoveries with record_facts in one call, "
    "alongside other tool calls or at the end, not as separate steps."
)


class NewFact(BaseModel):
    category: Category
    key: str
    value: str
    entity: str = store.PROJECT_ENTITY
    entity_kind: EntityKind | None = None
    source_file: str | None = None


def project_root() -> Path:
    override = os.environ.get("TOKEN_SAVER_ROOT")
    if override:
        return Path(override).resolve()
    return db.find_project_root(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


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
    """Find stored facts by category, entity name, and/or search words. Best first."""
    with _open() as (conn, root):
        facts = store.find_facts(
            conn, category=category, entity=entity, query=query, limit=min(limit, 50), root=root
        )
        return render.fact_lines(facts) or "No matching facts."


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


TOOLS = [get_overview, get_facts, record_facts, verify_fact, link_entities]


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
