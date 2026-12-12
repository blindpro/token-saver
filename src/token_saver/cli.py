"""Command line access to Token Saver.

Claude can run these with its shell tool in the same turn as other
commands, without loading MCP tool definitions first.

    token-saver overview
    token-saver find [WORDS...] [-c CATEGORY] [-e ENTITY]
    token-saver add CATEGORY KEY VALUE [-e ENTITY] [-k KIND] [-f FILE] [--user]
    token-saver system NAME SUMMARY [FILE...]
    token-saver verify ID confirmed|wrong [CORRECTION]
    token-saver scan

(Or: python -m token_saver ...)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import db, render, scanner, store


def project_root() -> Path:
    override = os.environ.get("TOKEN_SAVER_ROOT")
    if override:
        return Path(override).resolve()
    return db.find_project_root(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="token-saver", description="Project facts for Claude.")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("overview", help="Show the project overview.")

    f = sub.add_parser("find", help="Look up systems and facts.")
    f.add_argument("words", nargs="*")
    f.add_argument("-c", "--category", choices=sorted(store.CATEGORIES))
    f.add_argument("-e", "--entity")
    f.add_argument("-n", "--limit", type=int, default=10)

    a = sub.add_parser("add", help="Save a fact.")
    a.add_argument("category", choices=sorted(store.CATEGORIES))
    a.add_argument("key")
    a.add_argument("value")
    a.add_argument("-e", "--entity", default=store.PROJECT_ENTITY)
    a.add_argument("-k", "--kind", choices=sorted(store.ENTITY_KINDS))
    a.add_argument("-f", "--file", help="File the fact came from, for staleness tracking.")
    a.add_argument("--user", action="store_true", help="The user stated this fact.")

    s = sub.add_parser("system", help="Save a system: name, summary of how it works, its files.")
    s.add_argument("name")
    s.add_argument("summary")
    s.add_argument("files", nargs="*")

    v = sub.add_parser("verify", help="Confirm a fact, or mark it wrong.")
    v.add_argument("id", type=int)
    v.add_argument("outcome", choices=["confirmed", "wrong"])
    v.add_argument("correction", nargs="?")

    sub.add_parser("scan", help="Re-detect basic facts from project files.")
    return p


def run(argv: list[str] | None = None) -> str:
    args = build_parser().parse_args(argv)
    root = project_root()
    conn = db.open_project_db(root)
    try:
        if args.command == "overview":
            return render.overview(conn, root)
        if args.command == "find":
            return render.lookup(conn, root, category=args.category, entity=args.entity,
                                 query=" ".join(args.words) or None, limit=args.limit)
        if args.command == "add":
            fid, status = store.record_fact(
                conn, args.category, args.key, args.value, entity=args.entity,
                entity_kind=args.kind, source="user" if args.user else "claude",
                source_file=args.file, root=root)
            return f"{status} #{fid}"
        if args.command == "system":
            return store.set_system(conn, args.name, args.summary, args.files, root) + f" system {args.name}"
        if args.command == "verify":
            fact = store.verify_fact(conn, args.id, args.outcome, args.correction, root=root)
            return render.fact_line(fact) if fact else f"deleted #{args.id}"
        if args.command == "scan":
            counts = scanner.scan(conn, root)
            return ", ".join(f"{n} {k}" for k, n in counts.items())
        raise AssertionError(args.command)
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> None:
    try:
        print(run(argv))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
