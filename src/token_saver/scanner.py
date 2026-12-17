"""Find basic project facts with plain code: no AI, no tokens.

Each detector looks at well-known files and returns facts. scan() runs them
all and saves the results with source "scanner", so they never overwrite
what Claude or the user recorded. Re-running is cheap and refreshes
fingerprints, so scanner facts are only stale between scans.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from . import store

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".venv", "venv", "env", "__pycache__", "dist",
    "build", "target", "out", "bin", "obj", ".token_saver", ".idea", ".vscode", ".next",
    ".pytest_cache", ".mypy_cache", ".tox", "Library", "Temp", ".godot", "coverage",
}
MAX_FILES = 5000

LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".rs": "Rust",
    ".go": "Go", ".cs": "C#", ".java": "Java", ".kt": "Kotlin", ".cpp": "C++", ".cc": "C++",
    ".hpp": "C++", ".c": "C", ".h": "C", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
    ".lua": "Lua", ".gd": "GDScript", ".dart": "Dart", ".scala": "Scala", ".zig": "Zig",
    ".html": "HTML", ".css": "CSS", ".scss": "CSS", ".vue": "Vue", ".svelte": "Svelte",
    ".sh": "Shell", ".ps1": "PowerShell", ".nvgt": "NVGT (AngelScript)", ".bgt": "BGT",
}
# Languages that count as "markup" and should not win primary over real code.
SECONDARY_ONLY = {"HTML", "CSS", "Shell", "PowerShell"}

# Files that mark a folder as a project, so the hook does not create a
# database in, say, the home folder.
PROJECT_MARKERS = (
    ".git", "pyproject.toml", "setup.py", "requirements.txt", "package.json", "Cargo.toml",
    "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "Makefile", "CMakeLists.txt",
    "project.godot", "Dockerfile", "composer.json", "Gemfile",
)


@dataclass
class Found:
    category: str
    key: str
    value: str
    source_file: str | None = None


def is_project(root: Path) -> bool:
    root = Path(root).resolve()
    # Never the home folder or a drive root, even if a stray package.json sits there.
    if root == Path.home().resolve() or root == Path(root.anchor):
        return False
    return any((root / m).exists() for m in PROJECT_MARKERS) or any(root.glob("*.sln")) \
        or any(root.glob("*.csproj")) or any(root.glob("*.uproject"))


def _read(root: Path, name: str) -> str | None:
    try:
        return (root / name).read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        return None


# ---------------------------------------------------------------- detectors


def detect_languages(root: Path) -> list[Found]:
    counts: Counter[str] = Counter()
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            lang = LANGUAGES.get(Path(name).suffix.lower())
            if lang:
                counts[lang] += 1
            seen += 1
        if seen >= MAX_FILES:
            break
    if not counts:
        return []
    ranked = [lang for lang, _ in counts.most_common()]
    primary = next((l for l in ranked if l not in SECONDARY_ONLY), ranked[0])
    found = [Found("language", "primary", primary)]
    others = [l for l in ranked if l != primary][:4]
    if others:
        found.append(Found("language", "others", ", ".join(others)))
    return found


def detect_python(root: Path) -> list[Found]:
    found: list[Found] = []
    text = _read(root, "pyproject.toml")
    data: dict = {}
    if text is not None:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            data = {}
    tool = data.get("tool", {})
    project = data.get("project", {})

    if (root / "uv.lock").exists():
        found.append(Found("build", "package_manager", "uv (uv sync, uv run ...)", "uv.lock"))
    elif "poetry" in tool or (root / "poetry.lock").exists():
        found.append(Found("build", "package_manager", "poetry (poetry install, poetry run ...)",
                           "pyproject.toml" if "poetry" in tool else "poetry.lock"))
    elif (root / "Pipfile").exists():
        found.append(Found("build", "package_manager", "pipenv (pipenv install)", "Pipfile"))
    elif (root / "requirements.txt").exists():
        found.append(Found("build", "install", "pip install -r requirements.txt", "requirements.txt"))
    elif project:
        found.append(Found("build", "install", "pip install -e .", "pyproject.toml"))

    if project.get("requires-python"):
        found.append(Found("language", "python_version", project["requires-python"], "pyproject.toml"))
    for script, target in list(project.get("scripts", {}).items())[:3]:
        found.append(Found("run", f"script_{script}", f"{script} (runs {target})", "pyproject.toml"))

    pytest_cfg = tool.get("pytest", {}).get("ini_options")
    if pytest_cfg is not None or (root / "pytest.ini").exists() or (root / "conftest.py").exists():
        cmd = "python -m pytest"
        src = "pyproject.toml" if pytest_cfg is not None else ("pytest.ini" if (root / "pytest.ini").exists() else "conftest.py")
        found.append(Found("test", "command", cmd, src))
    elif (root / "tests").is_dir() and (text or (root / "requirements.txt").exists()):
        found.append(Found("test", "command", "python -m pytest (tests folder found; runner not configured)"))

    deps_text = (text or "") + (_read(root, "requirements.txt") or "")
    frameworks = [("django", "Django"), ("fastapi", "FastAPI"), ("flask", "Flask"),
                  ("pygame", "pygame"), ("arcade", "Arcade"), ("pyglet", "pyglet")]
    for needle, name in frameworks:
        if re.search(rf"(?im)^\W*{needle}\b|[\"']{needle}[\"'<>=~ ]", deps_text):
            found.append(Found("language", "framework", name,
                               "pyproject.toml" if text and needle in text.lower() else "requirements.txt"))
            break
    if (root / "manage.py").exists():
        found.append(Found("run", "command", "python manage.py runserver", "manage.py"))
    return found


def _claude_md_covers_deploy(root: Path) -> bool:
    return any(re.search(r"\bdeploy", _read(root, name) or "", re.IGNORECASE)
               for name in ("CLAUDE.md", ".claude/CLAUDE.md"))


def detect_node(root: Path) -> list[Found]:
    text = _read(root, "package.json")
    if text is None:
        return []
    try:
        pkg = json.loads(text)
    except json.JSONDecodeError:
        return [Found("gotcha", "package_json", "package.json is not valid JSON.", "package.json")]
    found: list[Found] = []
    pm, lock = "npm", None
    for lockfile, manager in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"),
                              ("bun.lockb", "bun"), ("bun.lock", "bun"), ("package-lock.json", "npm")):
        if (root / lockfile).exists():
            pm, lock = manager, lockfile
            break
    found.append(Found("build", "package_manager", pm, lock or "package.json"))
    found.append(Found("build", "install", f"{pm} install", lock or "package.json"))

    scripts = pkg.get("scripts", {})
    run = "npm run" if pm == "npm" else pm
    mapping = [("build", "build", "command"), ("test", "test", "command"),
               ("dev", "run", "dev"), ("start", "run", "start"), ("lint", "build", "lint"),
               ("check", "test", "check")]
    # The project's own quick check, if it names one: the first match wins.
    quick = next((s for s in ("test:quick", "check:quick", "test:fast", "check:fast", "test:unit")
                  if s in scripts), None)
    if quick:
        mapping.append((quick, "test", "quick"))
    for script, category, key in mapping:
        if script in scripts:
            cmd = f"{pm} test" if script == "test" and pm == "npm" else f"{run} {script}"
            found.append(Found(category, key, f"{cmd} ({scripts[script]})", "package.json"))
    # A deploy script may skip steps the project's own instructions require, such
    # as running the checks, so it never competes with a CLAUDE.md that covers deploying.
    if "deploy" in scripts and not _claude_md_covers_deploy(root):
        found.append(Found("deploy", "command",
                           f"{run} deploy ({scripts['deploy']}). Found in package.json; does not "
                           "replace the project's own deploy steps", "package.json"))

    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    frameworks = [("next", "Next.js"), ("nuxt", "Nuxt"), ("@sveltejs/kit", "SvelteKit"),
                  ("react", "React"), ("vue", "Vue"), ("svelte", "Svelte"), ("express", "Express"),
                  ("phaser", "Phaser"), ("three", "three.js"), ("pixi.js", "PixiJS"),
                  ("electron", "Electron"), ("vite", "Vite")]
    names = [name for dep, name in frameworks if dep in deps]
    if names:
        found.append(Found("language", "framework", ", ".join(names[:3]), "package.json"))
    for runner in ("vitest", "jest", "mocha", "playwright", "@playwright/test"):
        if runner in deps:
            found.append(Found("test", "runner", runner, "package.json"))
            break
    if (root / "tsconfig.json").exists():
        found.append(Found("language", "typescript", "TypeScript (tsconfig.json)", "tsconfig.json"))
    if pkg.get("engines", {}).get("node"):
        found.append(Found("language", "node_version", pkg["engines"]["node"], "package.json"))
    return found


def detect_other_builds(root: Path) -> list[Found]:
    found: list[Found] = []
    if (root / "Cargo.toml").exists():
        found += [Found("build", "command", "cargo build", "Cargo.toml"),
                  Found("test", "command", "cargo test", "Cargo.toml"),
                  Found("run", "command", "cargo run", "Cargo.toml")]
    if (root / "go.mod").exists():
        found += [Found("build", "command", "go build ./...", "go.mod"),
                  Found("test", "command", "go test ./...", "go.mod")]
    sln = sorted(root.glob("*.sln")) or sorted(root.glob("*.csproj"))
    if sln:
        found += [Found("build", "command", f"dotnet build {sln[0].name}", sln[0].name),
                  Found("test", "command", "dotnet test", sln[0].name)]
    if (root / "pom.xml").exists():
        found += [Found("build", "command", "mvn package", "pom.xml"),
                  Found("test", "command", "mvn test", "pom.xml")]
    for gradle in ("build.gradle", "build.gradle.kts"):
        if (root / gradle).exists():
            wrapper = "./gradlew" if (root / "gradlew").exists() else "gradle"
            found += [Found("build", "command", f"{wrapper} build", gradle),
                      Found("test", "command", f"{wrapper} test", gradle)]
            break
    if (root / "CMakeLists.txt").exists():
        found.append(Found("build", "command",
                           "cmake -S . -B build && cmake --build build", "CMakeLists.txt"))
    make = _read(root, "Makefile")
    if make is not None:
        targets = [t for t in re.findall(r"(?m)^([A-Za-z0-9_.-]+):(?!=)", make) if not t.startswith(".")]
        if targets:
            found.append(Found("build", "make_targets", "make " + ", make ".join(targets[:8]), "Makefile"))
    return found


def detect_game_engines(root: Path) -> list[Found]:
    found: list[Found] = []
    if (root / "project.godot").exists():
        found.append(Found("language", "engine", "Godot (open project.godot in the Godot editor)", "project.godot"))
    if (root / "Assets").is_dir() and (root / "ProjectSettings").is_dir():
        found.append(Found("language", "engine", "Unity (Assets and ProjectSettings folders)"))
    uproject = sorted(root.glob("*.uproject"))
    if uproject:
        found.append(Found("language", "engine", f"Unreal Engine ({uproject[0].name})", uproject[0].name))
    if (root / "main.lua").exists() and (root / "conf.lua").exists():
        found.append(Found("language", "engine", "LÖVE (run with: love .)", "conf.lua"))
    return found


def detect_docker(root: Path) -> list[Found]:
    found: list[Found] = []
    if (root / "Dockerfile").exists():
        found.append(Found("run", "docker", f"docker build -t {root.name.lower()} . (Dockerfile)", "Dockerfile"))
    for name in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"):
        text = _read(root, name)
        if text is not None:
            services = re.findall(r"(?m)^  ([A-Za-z0-9_.-]+):\s*$", text.split("services:", 1)[-1])
            note = f" (services: {', '.join(services[:8])})" if services else ""
            found.append(Found("run", "compose", f"docker compose up{note}", name))
            break
    return found


def detect_ci_and_deploy(root: Path) -> list[Found]:
    found: list[Found] = []
    workflows = sorted((root / ".github" / "workflows").glob("*.y*ml"))
    if workflows:
        names = ", ".join(w.name for w in workflows[:8])
        found.append(Found("deploy", "ci", f"GitHub Actions workflows: {names}"))
        for w in workflows:
            text = (w.read_text(encoding="utf-8", errors="replace") or "").lower()
            if "deploy" in w.name.lower() or "deploy" in text:
                found.append(Found("deploy", f"workflow_{w.stem}",
                                   f".github/workflows/{w.name} looks like a deploy workflow",
                                   f".github/workflows/{w.name}"))
    if (root / ".gitlab-ci.yml").exists():
        found.append(Found("deploy", "ci", "GitLab CI (.gitlab-ci.yml)", ".gitlab-ci.yml"))
    targets = [("vercel.json", "Vercel"), ("netlify.toml", "Netlify"), ("fly.toml", "Fly.io"),
               ("app.yaml", "Google App Engine"), ("serverless.yml", "Serverless Framework"),
               ("Procfile", "Heroku-style Procfile"), ("firebase.json", "Firebase"),
               ("render.yaml", "Render"), ("wrangler.toml", "Cloudflare Workers")]
    for file, name in targets:
        if (root / file).exists():
            found.append(Found("deploy", "target", f"{name} ({file})", file))
    if (root / "terraform").is_dir() or any(root.glob("*.tf")):
        found.append(Found("deploy", "infrastructure", "Terraform files present"))
    return found


# A plain-text readme often opens with a notice before saying what the project is.
_NOTICE = re.compile(r"(ai[- ]generated|generated by|written with|copyright|\(c\)|licen[cs]e|"
                     r"disclaimer|warning|note:|notice:)", re.IGNORECASE)


_LINKS_ONLY = re.compile(r"(\s*!?\[[^\]]*\]\([^)]*\)\s*[|,.-]?)+")
_NOT_DOCS = re.compile(r"(licen[cs]e|copying|third.?party|thirdparty|changelog)", re.IGNORECASE)


def _drop_title_line(paragraph: str) -> str:
    """Drop headings, and a plain-text title such as "Order Up", from the start of a paragraph."""
    lines = paragraph.split("\n")
    while lines and lines[0].lstrip().startswith("#"):
        lines.pop(0)
    if len(lines) > 1 and len(lines[0]) <= 60 and not lines[0].rstrip().endswith((".", "!", "?", ":", ",")):
        lines.pop(0)
    return "\n".join(lines).strip()


def detect_docs(root: Path) -> list[Found]:
    found: list[Found] = []
    readme = next((n for n in ("README.md", "README.rst", "README.txt", "README") if (root / n).exists()), None)
    if readme:
        text = _read(root, readme) or ""
        paragraphs = [_drop_title_line(p.strip()) for p in re.split(r"\n\s*\n", text) if p.strip()]
        body = next((p for p in paragraphs if p and not _NOTICE.match(p) and not _LINKS_ONLY.fullmatch(p)
                     and not p.startswith(("#", "[!", "<", "![", ">", "---", "***"))), None)
        if body:
            summary = " ".join(body.split())
            found.append(Found("overview", "summary", summary[:240] + ("..." if len(summary) > 240 else ""), readme))
    docs = sorted(p.name for p in root.glob("*.md")
                  if not p.name.lower().startswith("readme") and not _NOT_DOCS.search(p.name))
    doc_folders = sorted(d for d in root.iterdir() if d.is_dir() and "doc" in d.name.lower())
    for folder in doc_folders:
        docs += sorted(p.relative_to(root).as_posix() for p in folder.rglob("*.md")
                       if not _NOT_DOCS.search(p.name))[:12]
    if docs:
        found.append(Found("location", "docs", "Developer docs: " + ", ".join(docs)))
    env_example = next((n for n in (".env.example", ".env.sample", ".env.template") if (root / n).exists()), None)
    if env_example:
        names = re.findall(r"(?m)^\s*([A-Z][A-Z0-9_]*)\s*=", _read(root, env_example) or "")
        if names:
            found.append(Found("run", "env_vars",
                               f"Environment variables (from {env_example}): {', '.join(names[:12])}", env_example))
    return found


DETECTORS = [detect_languages, detect_python, detect_node, detect_other_builds,
             detect_game_engines, detect_docker, detect_ci_and_deploy, detect_docs]


def detect(root: str | Path) -> list[Found]:
    root = Path(root)
    found: list[Found] = []
    for detector in DETECTORS:
        try:
            found.extend(detector(root))
        except Exception:  # One broken detector must not stop the others.
            continue
    return found


def scan(conn: sqlite3.Connection, root: str | Path) -> dict[str, int]:
    """Detect facts and save them. Returns counts of saved, updated, unchanged."""
    counts = {"saved": 0, "updated": 0, "unchanged": 0}
    found = detect(root)
    if not any((f.category, f.key) == ("deploy", "command") for f in found):
        # Drop a deploy script saved by an earlier scan that should no longer be shown.
        with conn:
            conn.execute("DELETE FROM facts WHERE source = 'scanner' AND category = 'deploy'"
                         " AND key = 'command' AND source_file = 'package.json'")
    for f in found:
        _, status = store.record_fact(conn, f.category, f.key, f.value, source="scanner",
                                      source_file=f.source_file, root=root)
        counts[status] += 1
    return counts
