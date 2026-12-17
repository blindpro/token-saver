"""Claude Code SessionStart hook: put the project overview into context.

Whatever this prints is added to Claude's context at the start of a
session, so the overview arrives without spending a turn. It also runs the
scanner first, which costs no tokens.

Configure in Claude Code settings:
    "hooks": {"SessionStart": [{"hooks": [{"type": "command",
        "command": "<python> -m token_saver.hook"}]}]}
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from . import db, render, scanner


def cli_command() -> str:
    """How Claude should invoke the command line tool from its shell."""
    if shutil.which("token-saver"):
        return "token-saver"
    return f'"{Path(sys.executable).as_posix()}" -m token_saver'


def usage(cmd: str, has_claude_md: bool = False) -> str:
    name = "token-saver" if cmd == "token-saver" else "TS"
    lines = ["Token Saver commands. Run them with Bash, batched with other commands."]
    if name == "TS":
        lines.append(f"TS below means: {cmd}")
    lines += [
        f"  {name} find WORDS   look up a system or fact (e.g. find store purchase). Systems show the "
        "current line where each key function starts: read from there instead of searching",
        f'  {name} add CATEGORY KEY "VALUE" [-e ENTITY] [-f FILE]   save a lasting fact. '
        "Categories: build test run deploy dependency convention gotcha location language overview",
        f'  {name} system NAME "SUMMARY" FILE...   save a system. SUMMARY names the key functions '
        "and what each does (e.g. store_transact in server.nvgt: buy and sell, negative amount sells)",
        f'  {name} verify ID confirmed|wrong ["CORRECTION"]',
        "Before searching the codebase for a feature, try find, but only when a listed system or "
        "fact could cover it: if nothing listed matches, search the code directly. Always save "
        "build, run and setup commands once you have found them. Save as test.quick the fastest "
        "command that tests behaviour, preferring the project's own (a quick option of its check "
        "script, or one targeted test file). Never save a syntax-only check, such as node --check "
        "or py_compile, as test.quick, nor one that takes more than about a minute: save a slow "
        "one as test.full instead. If you know nothing better, save no test.quick. Otherwise save only what you already learned "
        "while doing the task and that took real effort to find: gotchas, where a system lives "
        "and its key functions. Never read or search more just to have something to save. "
        "Save in the same turn as your last other tool calls, before you write your answer, "
        "never after it: your final message must be the answer itself.",
        "After a small change, run the quickest check that covers it (test.quick if saved), not "
        "the full checks, unless the user asks for them or is about to deploy.",
    ]
    if has_claude_md:
        lines.append("This project has its own CLAUDE.md, already in context: answer from it "
                     "without a find, and never save a fact it already states.")
    return "\n".join(lines)


def session_context(cwd: str | Path) -> str:
    root = Path(os.environ["TOKEN_SAVER_ROOT"]) if os.environ.get("TOKEN_SAVER_ROOT") else db.find_project_root(cwd)
    cmd = cli_command()
    if not db.db_path_for(root).exists() and not scanner.is_project(root):
        return ""  # Not a project folder: stay silent, create nothing.
    conn = db.open_project_db(root)
    try:
        scanner.scan(conn, root)
        has_claude_md = (Path(root) / "CLAUDE.md").is_file() or (Path(root) / ".claude" / "CLAUDE.md").is_file()
        return "Token Saver. " + render.overview(conn, root) + "\n" + usage(cmd, has_claude_md)
    finally:
        conn.close()


# Kept for the tests and for anyone calling the old name.
overview_for = session_context


def main() -> None:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        data = {}
    try:
        text = session_context(data.get("cwd") or os.getcwd())
        if text:
            print(text)
    except Exception as e:  # A broken hook must never block a session.
        print(f"Token Saver hook error: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
