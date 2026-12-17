"""Compact plain-text rendering of facts for Claude.

Plain lines cost far fewer tokens than JSON. One fact per line, for example:

    #12 build.command: npm run build (scanner, package.json, POSSIBLY STALE)
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from . import store, symbols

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
    ("location", 3),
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
    if not counts and not all_links and not store.list_systems(conn):
        return (
            "No facts stored for this project yet. Explore as usual, then save "
            "lasting facts (how to build, test, run, deploy; gotchas) with record_facts."
        )
    lines: list[str] = [
        "Stored project facts. Use them directly, without re-checking, unless marked POSSIBLY STALE."
    ]
    shown = 0
    any_stale = False
    for category, limit in OVERVIEW_SECTIONS:
        facts = store.find_facts(conn, category=category, limit=limit, root=root)
        if category == "location":  # a system's files are shown when the system is looked up
            facts = [f for f in facts if f.entity == store.PROJECT_ENTITY]
        lines.extend(fact_line(f) for f in facts)
        shown += len(facts)
        any_stale = any_stale or any(f.stale for f in facts)
    lines.extend(f"link: {l.from_entity} {l.relation} {l.to_entity}" for l in all_links[:5])
    systems = store.list_systems(conn)
    if systems:
        lines.append(f"systems (look up for files and how they work): {', '.join(systems[:30])}")
    else:
        lines.append("systems: none saved yet, so search the code for features directly.")

    total = sum(counts.values())
    if total > shown:
        rest = ", ".join(f"{c} {n}" for c, n in sorted(counts.items()))
        lines.append(f"{total - shown} more facts; by category: {rest}. Look them up with find.")
    if any_stale:
        lines.append("Stale facts: check the named file, then verify the fact (confirmed or wrong).")
    return "\n".join(lines)


def system_block(system: store.System, root=None, query: str | None = None) -> str:
    lines = [f"system {system.name}: {system.summary or '(no summary)'}"]
    if system.files:
        files = [f + (" (MISSING)" if f in system.missing else "") for f in system.files]
        lines.append("  files: " + ", ".join(files))
    defs = []
    if root is not None and system.files and system.summary:
        defs = symbols.find_definitions(root, system.files, symbols.candidate_names(system.summary))
        if defs:
            lines.append("  functions start at (current): "
                         + ", ".join(f"{n} {f}:{line}" for n, f, line in defs))
    if root is not None and system.files and query:
        more = symbols.matching_definitions(
            root, system.files, query, skip={n for n, _, _ in defs},
            system_text=" ".join([system.name, system.summary or "", *system.files]))
        if more:
            lines.append("  other functions matching your words (current): "
                         + ", ".join(f"{n} {f}:{line}" for n, f, line in more))
    lines.extend("  " + fact_line(f) for f in system.facts)
    return "\n".join(lines)


def lookup(conn: sqlite3.Connection, root, *, category=None, entity=None, query=None, limit=10) -> str:
    """Systems matching the words first, then matching facts."""
    blocks: list[str] = []
    shown_systems: set[str] = set()
    names = [entity] if entity else (store.find_entities(conn, query) if query else [])
    for name in names:
        system = store.get_system(conn, name, root)
        if system and (system.summary or system.files or system.facts):
            blocks.append(system_block(system, root, query))
            shown_systems.add(system.name)
    facts = store.find_facts(conn, category=category, entity=entity, query=query, limit=limit, root=root)
    facts = [f for f in facts if f.entity not in shown_systems]
    if facts:
        blocks.append(fact_lines(facts))
    return "\n".join(blocks) or "No matching facts."
