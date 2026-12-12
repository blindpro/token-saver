"""Claude Code SessionStart hook: put the project overview into context.

Whatever this prints is added to Claude's context at the start of a
session, so the overview arrives without spending a tool call (a turn).

Configure in Claude Code settings:
    "hooks": {"SessionStart": [{"hooks": [{"type": "command",
        "command": "<venv python> -m token_saver.hook"}]}]}
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import db, render


def overview_for(cwd: str | Path) -> str:
    root = Path(os.environ["TOKEN_SAVER_ROOT"]) if os.environ.get("TOKEN_SAVER_ROOT") else db.find_project_root(cwd)
    if not db.db_path_for(root).exists():
        # Do not create a database just by starting a session.
        return "Token Saver: no facts stored for this project yet. Save lasting discoveries with record_facts."
    conn = db.open_project_db(root)
    try:
        return "Token Saver. " + render.overview(conn, root)
    finally:
        conn.close()


def main() -> None:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        data = {}
    try:
        print(overview_for(data.get("cwd") or os.getcwd()))
    except Exception as e:  # A broken hook must never block a session.
        print(f"Token Saver hook error: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
