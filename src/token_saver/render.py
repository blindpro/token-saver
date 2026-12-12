"""Compact plain-text rendering of facts for Claude.

Plain lines cost far fewer tokens than JSON. One fact per line, for example:

    #12 build.command: npm run build (scanner, package.json, POSSIBLY STALE)
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from . import store

# Order and per-category limits for the overview.
OVERVIEW_SECTIONS: list[tuple[str, int]] = [
    ("overview", 2),
    ("language", 4),
    ("build", 4),
    ("test", 3),
    ("run", 3),
    ("deploy", 3),
    ("gotcha", 5),
    ("convention", 3),
]


def _age(timestamp: str | None, now: datetime | None = None) -> str | None:
    if not timestamp:
        return None
    try:
        then = datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    days = ((now or datetime.now(timezone.utc)) - then).days
    if days <= 0:
        return "today"
    return "1 day ago" if days == 1 else f"{days} days ago"


def fact_line(fact: store.Fact, now: datetime | None = None) -> str:
    label = f"{fact.category}.{fact.key}"
    if fact.entity != store.PROJECT_ENTITY:
        label = f"{fact.entity} {label}"
    notes = [fact.source]
    if fact.source_file:
        notes.append(fact.source_file)
    if fact.verified_at:
        notes.append("verified " + (_age(fact.verified_at, now) or fact.verified_at))
    if fact.stale:
        notes.append("POSSIBLY STALE")
    return f"#{fact.id} {label}: {fact.value} ({', '.join(notes)})"


def fact_lines(facts: list[store.Fact]) -> str:
    return "\n".join(fact_line(f) for f in facts)


def overview(conn: sqlite3.Connection, root) -> str:
    counts = store.count_facts_by_category(conn)
    all_links = store.get_links(conn)
    if not counts and not all_links:
        return (
            "No facts stored for this project yet. Explore as usual, then save "
            "lasting facts (how to build, test, run, deploy; gotchas) with record_facts."
        )
    lines: list[str] = [
        "Stored project facts. Use them directly, without re-checking, unless marked POSSIBLY STALE."
    ]
    shown = 0
    for category, limit in OVERVIEW_SECTIONS:
        facts = store.find_facts(conn, category=category, limit=limit, root=root)
        lines.extend(fact_line(f) for f in facts)
        shown += len(facts)
    lines.extend(f"link: {l.from_entity} {l.relation} {l.to_entity}" for l in all_links[:5])

    total = sum(counts.values())
    if total > shown:
        rest = ", ".join(f"{c} {n}" for c, n in sorted(counts.items()))
        lines.append(f"{total - shown} more facts; by category: {rest}. Use get_facts.")
    if any("POSSIBLY STALE" in l for l in lines):
        lines.append("Stale facts: check the named file, then verify_fact.")
    return "\n".join(lines)
