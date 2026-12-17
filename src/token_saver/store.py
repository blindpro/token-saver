"""Reading and writing facts, entities and links.

Everything here takes an open sqlite3 connection from token_saver.db. The MCP
server is a thin layer on top of these functions.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

PROJECT_ENTITY = "project"

CATEGORIES = {
    "overview",
    "language",
    "build",
    "test",
    "run",
    "deploy",
    "dependency",
    "convention",
    "gotcha",
    "location",
}

# Categories that hold a list of separate statements. In every other category
# a (entity, key, source) triple has one value, and recording it again
# replaces that value.
MULTI_VALUED = {"convention", "gotcha"}

ENTITY_KINDS = {"project", "system", "module", "service", "command", "file", "external", "environment"}

SOURCES = ("user", "claude", "scanner")
DEFAULT_CONFIDENCE = {"user": 1.0, "claude": 0.7, "scanner": 0.8}
# When facts disagree, the user's word beats Claude's, which beats the scanner.
SOURCE_RANK = {"user": 0, "claude": 1, "scanner": 2}


@dataclass
class Fact:
    id: int
    entity: str
    entity_kind: str
    category: str
    key: str
    value: str
    source: str
    confidence: float
    source_file: str | None
    source_hash: str | None
    verified_at: str | None
    updated_at: str
    # None means "cannot tell" (no source file, or no project root given).
    stale: bool | None = None


@dataclass
class Link:
    from_entity: str
    relation: str
    to_entity: str
    note: str | None


# ---------------------------------------------------------------- helpers


def file_hash(path: str | Path) -> str | None:
    """SHA-256 of a file's contents, or None if the file does not exist."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        return None


def _relative(root: str | Path, file: str | Path) -> str:
    """Store source files relative to the project root, with forward slashes."""
    file = Path(file)
    if file.is_absolute():
        try:
            file = file.resolve().relative_to(Path(root).resolve())
        except ValueError:
            pass
    return file.as_posix()


def _check(value: str, allowed: set[str] | tuple[str, ...], what: str) -> None:
    if value not in allowed:
        raise ValueError(f"Unknown {what} {value!r}. Use one of: {', '.join(sorted(allowed))}.")


def _row_to_fact(row: sqlite3.Row) -> Fact:
    return Fact(
        id=row["id"],
        entity=row["entity"],
        entity_kind=row["entity_kind"],
        category=row["category"],
        key=row["key"],
        value=row["value"],
        source=row["source"],
        confidence=row["confidence"],
        source_file=row["source_file"],
        source_hash=row["source_hash"],
        verified_at=row["verified_at"],
        updated_at=row["updated_at"],
    )


_FACT_SELECT = """
    SELECT f.id, e.name AS entity, e.kind AS entity_kind, f.category, f.key,
           f.value, f.source, f.confidence, f.source_file, f.source_hash,
           f.verified_at, f.updated_at
    FROM facts f JOIN entities e ON e.id = f.entity_id
"""


# ---------------------------------------------------------------- entities


def get_or_create_entity(
    conn: sqlite3.Connection, name: str, kind: str | None = None, summary: str | None = None
) -> int:
    """Return the id of the entity with this name, creating it if needed.

    Kind defaults to "project" for the project entity and "module" otherwise.
    A kind or summary given for an existing entity updates it.
    """
    name = name.strip()
    if not name:
        raise ValueError("Entity name must not be empty.")
    if kind is not None:
        _check(kind, ENTITY_KINDS, "entity kind")
    row = conn.execute("SELECT id FROM entities WHERE name = ?", (name,)).fetchone()
    with conn:
        if row:
            if kind is not None or summary is not None:
                conn.execute(
                    "UPDATE entities SET kind = COALESCE(?, kind), summary = COALESCE(?, summary),"
                    " updated_at = datetime('now') WHERE id = ?",
                    (kind, summary, row["id"]),
                )
            return row["id"]
        if kind is None:
            kind = "project" if name == PROJECT_ENTITY else "module"
        cur = conn.execute(
            "INSERT INTO entities (kind, name, summary) VALUES (?, ?, ?)", (kind, name, summary)
        )
        return cur.lastrowid


def list_entities(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT id, kind, name, summary FROM entities ORDER BY kind, name").fetchall()


# ---------------------------------------------------------------- facts


def record_fact(
    conn: sqlite3.Connection,
    category: str,
    key: str,
    value: str,
    *,
    entity: str = PROJECT_ENTITY,
    entity_kind: str | None = None,
    source: str = "claude",
    confidence: float | None = None,
    source_file: str | Path | None = None,
    root: str | Path | None = None,
) -> tuple[int, str]:
    """Save a fact and return (fact id, "saved" | "updated" | "unchanged").

    Single-valued categories keep one value per entity, key and source, so a
    scanner fact never overwrites one from Claude or the user: both are kept
    and the reader decides. Multi-valued categories (gotchas, conventions)
    keep every distinct value.

    When source_file and root are given, the file's fingerprint is stored so
    the fact can be flagged as stale when the file changes.
    """
    category = category.strip().lower()
    key = key.strip()
    value = value.strip()
    _check(category, CATEGORIES, "category")
    _check(source, SOURCES, "source")
    if not key or not value:
        raise ValueError("Key and value must not be empty.")
    if confidence is None:
        confidence = DEFAULT_CONFIDENCE[source]
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("Confidence must be between 0 and 1.")

    rel_file = source_hash = None
    if source_file is not None:
        rel_file = _relative(root, source_file) if root is not None else Path(source_file).as_posix()
        if root is not None:
            source_hash = file_hash(Path(root) / rel_file)

    entity_id = get_or_create_entity(conn, entity, entity_kind)

    if category in MULTI_VALUED:
        existing = conn.execute(
            "SELECT id, value, source FROM facts"
            " WHERE entity_id = ? AND category = ? AND lower(value) = lower(?)",
            (entity_id, category, value),
        ).fetchone()
    else:
        existing = conn.execute(
            "SELECT id, value, source FROM facts"
            " WHERE entity_id = ? AND category = ? AND key = ? AND source = ?",
            (entity_id, category, key, source),
        ).fetchone()

    with conn:
        if existing is None:
            cur = conn.execute(
                "INSERT INTO facts (entity_id, category, key, value, source, confidence,"
                " source_file, source_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (entity_id, category, key, value, source, confidence, rel_file, source_hash),
            )
            return cur.lastrowid, "saved"

        same_value = existing["value"] == value or (
            category in MULTI_VALUED and existing["value"].lower() == value.lower()
        )
        if same_value and source != "scanner":
            # Saying the same thing again counts as a confirmation.
            conn.execute(
                "UPDATE facts SET confidence = MAX(confidence, ?),"
                " source_file = COALESCE(?, source_file), source_hash = COALESCE(?, source_hash),"
                " updated_at = datetime('now') WHERE id = ?",
                (confidence, rel_file, source_hash, existing["id"]),
            )
            return existing["id"], "unchanged"

        if same_value:
            # The scanner re-reading an unchanged value: just refresh its fingerprint.
            conn.execute(
                "UPDATE facts SET source_file = ?, source_hash = ?, updated_at = datetime('now')"
                " WHERE id = ?",
                (rel_file, source_hash, existing["id"]),
            )
            return existing["id"], "unchanged"

        conn.execute(
            "UPDATE facts SET key = ?, value = ?, source = ?, confidence = ?, source_file = ?,"
            " source_hash = ?, updated_at = datetime('now') WHERE id = ?",
            (key, value, source, confidence, rel_file, source_hash, existing["id"]),
        )
        return existing["id"], "updated"


def get_fact(conn: sqlite3.Connection, fact_id: int, root: str | Path | None = None) -> Fact | None:
    row = conn.execute(_FACT_SELECT + " WHERE f.id = ?", (fact_id,)).fetchone()
    if row is None:
        return None
    fact = _row_to_fact(row)
    if root is not None:
        fact.stale = is_stale(fact, root)
    return fact


def _fts_query(text: str) -> str | None:
    """Turn free text into a safe FTS5 query: any of the words, prefix match."""
    words = re.findall(r"\w+", text.lower())
    if not words:
        return None
    return " OR ".join(f'"{w}"*' for w in words)


def find_facts(
    conn: sqlite3.Connection,
    *,
    category: str | None = None,
    entity: str | None = None,
    query: str | None = None,
    limit: int = 10,
    root: str | Path | None = None,
) -> list[Fact]:
    """Find facts, best first.

    With a query, results are ranked by text relevance. Otherwise the most
    trusted facts come first: by source (user, then Claude, then scanner),
    then confidence, then most recently updated.

    When root is given, each fact's stale flag is filled in.
    """
    where: list[str] = []
    params: list[object] = []
    if category:
        category = category.strip().lower()
        _check(category, CATEGORIES, "category")
        where.append("f.category = ?")
        params.append(category)
    if entity:
        where.append("e.name = ?")
        params.append(entity.strip())

    sql = _FACT_SELECT
    order = (
        " ORDER BY CASE f.source WHEN 'user' THEN 0 WHEN 'claude' THEN 1 ELSE 2 END,"
        " f.confidence DESC, f.updated_at DESC, f.id DESC"
    )
    fts = _fts_query(query) if query else None
    if query and fts is None:
        return []
    if fts:
        sql += " JOIN facts_search s ON s.rowid = f.id"
        where.append("facts_search MATCH ?")
        params.append(fts)
        order = " ORDER BY bm25(facts_search), f.confidence DESC"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += order + " LIMIT ?"
    params.append(max(1, int(limit)))

    facts = [_row_to_fact(r) for r in conn.execute(sql, params).fetchall()]
    if root is not None:
        for fact in facts:
            fact.stale = is_stale(fact, root)
    return facts


def count_facts_by_category(conn: sqlite3.Connection) -> dict[str, int]:
    # A system's file list is stored as location facts keyed by the path; it is
    # part of the system, not a fact of its own, so it is not counted.
    rows = conn.execute(
        "SELECT f.category, COUNT(*) AS n FROM facts f JOIN entities e ON e.id = f.entity_id"
        " WHERE NOT (f.category = 'location' AND f.key = f.value AND e.kind != 'project')"
        " GROUP BY f.category"
    ).fetchall()
    return {r["category"]: r["n"] for r in rows}


def verify_fact(
    conn: sqlite3.Connection,
    fact_id: int,
    outcome: str,
    correction: str | None = None,
    root: str | Path | None = None,
) -> Fact | None:
    """Confirm a fact, or mark it wrong.

    confirmed: refreshes verified_at, raises confidence, and refreshes the
    source file fingerprint so the fact is no longer stale.
    wrong: replaces the value with the correction, or deletes the fact when
    no correction is given (then returns None).
    """
    fact = get_fact(conn, fact_id)
    if fact is None:
        raise ValueError(f"No fact with id {fact_id}.")
    new_hash = None
    if root is not None and fact.source_file:
        new_hash = file_hash(Path(root) / fact.source_file)

    with conn:
        if outcome == "confirmed":
            conn.execute(
                "UPDATE facts SET verified_at = datetime('now'),"
                " confidence = MIN(1.0, MAX(confidence, 0.9)),"
                " source_hash = COALESCE(?, source_hash), updated_at = datetime('now')"
                " WHERE id = ?",
                (new_hash, fact_id),
            )
        elif outcome == "wrong":
            if correction is None or not correction.strip():
                conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
                return None
            # A correction is first-hand knowledge, so it becomes Claude's fact.
            conn.execute(
                "UPDATE facts SET value = ?, source = CASE source WHEN 'user' THEN 'user'"
                " ELSE 'claude' END, confidence = 0.9, verified_at = datetime('now'),"
                " source_hash = COALESCE(?, source_hash), updated_at = datetime('now')"
                " WHERE id = ?",
                (correction.strip(), new_hash, fact_id),
            )
        else:
            raise ValueError("Outcome must be 'confirmed' or 'wrong'.")
    return get_fact(conn, fact_id, root)


def delete_fact(conn: sqlite3.Connection, fact_id: int) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------- staleness


def is_stale(fact: Fact, root: str | Path) -> bool | None:
    """True if the fact's source file changed or vanished since it was recorded.

    None when there is nothing to compare (no source file or no stored hash).
    """
    if not fact.source_file:
        return None
    if not fact.source_hash:
        # Tracked by existence only (for example a system's files, which are
        # edited all the time): stale once the file is gone.
        return not (Path(root) / fact.source_file).exists()
    return file_hash(Path(root) / fact.source_file) != fact.source_hash


# ---------------------------------------------------------------- systems


@dataclass
class System:
    name: str
    summary: str | None
    files: list[str]
    missing: list[str]
    facts: list[Fact]


def set_system(
    conn: sqlite3.Connection,
    name: str,
    summary: str | None,
    files: list[str] | None = None,
    root: str | Path | None = None,
    source: str = "claude",
) -> str:
    """Record a system (a feature area such as "match" or "inventory"): a short
    summary of how it works and the files that implement it. Files are added
    to any already recorded. Returns "saved" or "updated"."""
    existed = conn.execute("SELECT 1 FROM entities WHERE name = ?", (name.strip(),)).fetchone()
    get_or_create_entity(conn, name, "system", summary.strip() if summary else None)
    for file in files or []:
        rel = _relative(root, file) if root is not None else Path(file).as_posix()
        # One location fact per file, keyed by the path, tracked by existence only.
        fid, _ = record_fact(conn, "location", rel, rel, entity=name, source=source)
        with conn:
            conn.execute("UPDATE facts SET source_file = ?, source_hash = NULL WHERE id = ?", (rel, fid))
    return "updated" if existed else "saved"


def get_system(conn: sqlite3.Connection, name: str, root: str | Path | None = None) -> System | None:
    row = conn.execute("SELECT name, summary FROM entities WHERE name = ?", (name.strip(),)).fetchone()
    if row is None:
        return None
    facts = find_facts(conn, entity=row["name"], limit=50, root=root)
    files = [f.value for f in facts if f.category == "location" and f.key == f.value]
    missing = [f.value for f in facts if f.category == "location" and f.key == f.value and f.stale]
    other = [f for f in facts if not (f.category == "location" and f.key == f.value)]
    return System(row["name"], row["summary"], files, missing, other)


FILLER = {"the", "system", "how", "does", "do", "work", "works", "and", "of", "where", "which", "what",
          "when", "why", "is", "are", "in", "to", "it", "for", "with", "on", "an", "file", "function",
          "name", "names", "this", "that", "from"}


def find_entities(conn: sqlite3.Connection, text: str, limit: int = 3) -> list[str]:
    """Names of non-project entities whose name or summary match the words, best first."""
    words = [w for w in re.findall(r"\w+", text.lower()) if len(w) > 1]
    words = [w for w in words if w not in FILLER] or words
    if not words:
        return []
    rows = conn.execute(
        "SELECT name, lower(name) AS n, lower(COALESCE(summary, '')) || ' ' || lower(COALESCE("
        "(SELECT group_concat(f.value, ' ') FROM facts f WHERE f.entity_id = e.id AND f.category = 'location'),"
        " '')) AS s FROM entities e WHERE kind != 'project'"
    ).fetchall()

    def match(w: str, n: str, s: str) -> int:
        return 3 if w == n else 2 if w in n else 1 if w in s else 0

    def stem_match(w: str, n: str, s: str) -> int:
        return 1 if len(w) >= 5 and (w[:5] in n or w[:5] in s) else 0

    scored = []
    # Exact words first. Only when nothing matches, try the first five letters,
    # so "bundler" still finds a system whose file is bundling.cpp.
    for scorer in (match, stem_match):
        for r in rows:
            score = sum(scorer(w, r["n"], r["s"]) for w in words)
            if score:
                scored.append((-score, r["name"]))
        if scored:
            break
    return [name for _, name in sorted(scored)[:limit]]


def list_systems(conn: sqlite3.Connection) -> list[str]:
    return [r["name"] for r in conn.execute("SELECT name FROM entities WHERE kind = 'system' ORDER BY name")]


# ---------------------------------------------------------------- links


def link_entities(
    conn: sqlite3.Connection,
    from_entity: str,
    relation: str,
    to_entity: str,
    note: str | None = None,
    *,
    from_kind: str | None = None,
    to_kind: str | None = None,
) -> str:
    """Record a relationship. Returns "saved" or "updated"."""
    relation = relation.strip().lower().replace(" ", "_")
    if not relation:
        raise ValueError("Relation must not be empty.")
    a = get_or_create_entity(conn, from_entity, from_kind)
    b = get_or_create_entity(conn, to_entity, to_kind)
    existing = conn.execute(
        "SELECT id FROM links WHERE from_entity_id = ? AND to_entity_id = ? AND relation = ?",
        (a, b, relation),
    ).fetchone()
    with conn:
        if existing:
            if note is not None:
                conn.execute("UPDATE links SET note = ? WHERE id = ?", (note, existing["id"]))
            return "updated"
        conn.execute(
            "INSERT INTO links (from_entity_id, to_entity_id, relation, note) VALUES (?, ?, ?, ?)",
            (a, b, relation, note),
        )
    return "saved"


def get_links(conn: sqlite3.Connection, entity: str | None = None) -> list[Link]:
    """Links touching an entity (either direction), or all links."""
    sql = """
        SELECT a.name AS from_entity, l.relation, b.name AS to_entity, l.note
        FROM links l
        JOIN entities a ON a.id = l.from_entity_id
        JOIN entities b ON b.id = l.to_entity_id
    """
    params: tuple = ()
    if entity:
        sql += " WHERE a.name = ? OR b.name = ?"
        params = (entity, entity)
    sql += " ORDER BY a.name, l.relation, b.name"
    return [Link(**dict(r)) for r in conn.execute(sql, params).fetchall()]
