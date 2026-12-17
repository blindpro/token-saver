"""Find where functions start, live, so line numbers are never stale.

A system's summary names its key functions. When the system is looked up,
we search its files for the definitions of those names and report the
current line of each, so Claude can read just that part of a file.
"""

from __future__ import annotations

import re
from pathlib import Path

MAX_BYTES = 2_000_000
NOT_TYPES = {"return", "if", "while", "for", "switch", "else", "new", "case", "await", "throw", "and", "or", "not"}


def candidate_names(summary: str) -> list[str]:
    """Words in a summary that look like code identifiers (snake_case or camelCase)."""
    seen: list[str] = []
    for word in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", summary or ""):
        looks_like_code = "_" in word.strip("_") or re.search(r"[a-z][A-Z]", word)
        if looks_like_code and len(word) >= 4 and word not in seen:
            seen.append(word)
    return seen


def _definition_pattern(name: str | None = None) -> re.Pattern[str]:
    """A definition of name, or with name None, of any function (its name in a group n<i>)."""
    groups = iter(range(10))
    def n() -> str:
        return re.escape(name) if name else rf"(?P<n{next(groups)}>[A-Za-z_][A-Za-z0-9_]*)"
    return re.compile(
        rf"^\s*(?:"
        rf"(?:async\s+)?def\s+{n()}\s*\("                                   # Python
        rf"|(?:export\s+)?(?:async\s+)?function\*?\s+{n()}\s*\("            # JavaScript
        rf"|func\s+(?:\([^)]*\)\s*)?{n()}\s*\(|fn\s+{n()}\b"                # Go, Rust
        rf"|(?:const|let|var)\s+{n()}\s*=\s*(?:async\s*)?(?:function|\()"   # JS arrow
        rf"|(?P<type>[\w:<>\[\],&@*]+(?:\s+[\w:<>\[\],&@*]+)*)\s+[*&@]*(?:[\w~]+::)*{n()}\s*\([^;]*$"  # C-like
        rf"|{n()}\s*\([^;]*\)\s*\{{\s*$"                                   # JS method
        rf")"
    )


_ANY = _definition_pattern()
_NAME_PARTS = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")


def _defined_name(line: str) -> str | None:
    m = _ANY.match(line)
    if not m or (m.group("type") and m.group("type").split()[0] in NOT_TYPES):
        return None
    return next((v for k, v in m.groupdict().items() if k != "type" and v), None)


def _stem(word: str) -> str:
    return word.lower()[:5]


def matching_definitions(root: str | Path, files: list[str], query: str, skip: set[str] = frozenset(),
                         limit: int = 5, system_text: str = "") -> list[tuple[str, str, int]]:
    """Functions defined in the files whose names share words with the query, best first.

    A system's summary cannot name every function, so a lookup for "bundler copy
    libraries" should still point at copy_shared_libraries in a system file.
    Words that already appear in system_text (the system's name, summary and
    files) only found the system, so the functions are matched on the others.
    """
    words = {_stem(w) for w in re.findall(r"[A-Za-z]{3,}", query or "")}
    system_text = system_text.lower()
    words = {w for w in words if w not in system_text}
    if not words:
        return []
    need = min(2, len(words))
    scored: list[tuple[int, str, str, int]] = []
    for rel in files:
        path = Path(root) / rel
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        seen: set[str] = set()
        for number, line in enumerate(lines, 1):
            if "(" not in line and "fn " not in line:
                continue
            name = _defined_name(line)
            if not name or name in skip or name in seen:
                continue
            parts = {_stem(part) for part in _NAME_PARTS.findall(name) if len(part) >= 3}
            score = len(words & parts)
            if score >= need:
                seen.add(name)
                scored.append((-score, name, rel, number))
    scored.sort()
    return [(name, rel, number) for _, name, rel, number in scored[:limit]]


def find_definitions(root: str | Path, files: list[str], names: list[str]) -> list[tuple[str, str, int]]:
    """(name, file, line) for each name whose definition is found in the files."""
    found: list[tuple[str, str, int]] = []
    remaining = list(names)
    for rel in files:
        if not remaining:
            break
        path = Path(root) / rel
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for name in list(remaining):
            pattern = _definition_pattern(name)
            for number, line in enumerate(lines, 1):
                if name not in line:
                    continue
                m = pattern.match(line)
                if m and not (m.group("type") and m.group("type").split()[0] in NOT_TYPES):
                    found.append((name, rel, number))
                    remaining.remove(name)
                    break
    return found
