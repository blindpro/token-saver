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


def _definition_pattern(name: str) -> re.Pattern[str]:
    n = re.escape(name)
    return re.compile(
        rf"^\s*(?:"
        rf"(?:async\s+)?def\s+{n}\s*\("                                   # Python
        rf"|(?:export\s+)?(?:async\s+)?function\*?\s+{n}\s*\("            # JavaScript
        rf"|func\s+(?:\([^)]*\)\s*)?{n}\s*\(|fn\s+{n}\b"                  # Go, Rust
        rf"|(?:const|let|var)\s+{n}\s*=\s*(?:async\s*)?(?:function|\()"   # JS arrow
        rf"|(?P<type>[\w:<>\[\],&@*]+(?:\s+[\w:<>\[\],&@*]+)*)\s+{n}\s*\([^;]*$"  # C-like
        rf"|{n}\s*\([^;]*\)\s*\{{\s*$"                                   # JS method
        rf")"
    )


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
