import json
from pathlib import Path

from token_saver import db, scanner, store


def facts_of(root: Path) -> dict[str, str]:
    return {f"{f.category}.{f.key}": f.value for f in scanner.detect(root)}


def test_node_project(tmp_path: Path):
    (tmp_path / "package.json").write_text(json.dumps({
        "scripts": {"build": "vite build", "test": "vitest", "dev": "vite"},
        "dependencies": {"phaser": "3"}, "devDependencies": {"vite": "5", "vitest": "1"},
    }))
    (tmp_path / "pnpm-lock.yaml").write_text("")
    (tmp_path / "tsconfig.json").write_text("{}")
    (tmp_path / "src").mkdir()
    for name in ("main.ts", "scene.ts", "util.js"):
        (tmp_path / "src" / name).write_text("")
    f = facts_of(tmp_path)
    assert f["build.package_manager"] == "pnpm"
    assert f["build.command"] == "pnpm build (vite build)"
    assert f["test.command"] == "pnpm test (vitest)"
    assert f["run.dev"] == "pnpm dev (vite)"
    assert f["language.framework"] == "Phaser, Vite"
    assert f["language.primary"] == "TypeScript"
    assert f["test.runner"] == "vitest"


def test_npm_test_has_no_run(tmp_path: Path):
    (tmp_path / "package.json").write_text('{"scripts": {"test": "jest"}}')
    assert facts_of(tmp_path)["test.command"] == "npm test (jest)"


def test_node_check_deploy_and_quick_scripts(tmp_path: Path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {
        "check": "node tools/run_checks.js", "deploy": "git push", "test:unit": "jest unit"}}))
    f = facts_of(tmp_path)
    assert f["test.check"] == "npm run check (node tools/run_checks.js)"
    assert f["deploy.command"].startswith("npm run deploy (git push)")
    assert "does not replace the project's own deploy steps" in f["deploy.command"]
    assert f["test.quick"] == "npm run test:unit (jest unit)"


def test_claude_md_deploy_steps_win_over_the_script(tmp_path: Path):
    (tmp_path / "package.json").write_text('{"scripts": {"deploy": "git push"}}')
    conn = db.connect(":memory:")
    scanner.scan(conn, tmp_path)
    assert store.find_facts(conn, category="deploy")
    (tmp_path / "CLAUDE.md").write_text("Deploy with deploy.bat.")
    scanner.scan(conn, tmp_path)
    assert not store.find_facts(conn, category="deploy")


def test_no_quick_check_is_invented(tmp_path: Path):
    (tmp_path / "package.json").write_text('{"scripts": {"check": "node c.js"}}')
    assert "test.quick" not in facts_of(tmp_path)


def test_python_project(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "g"\nrequires-python = ">=3.11"\ndependencies = ["pygame>=2"]\n'
        '[project.scripts]\ngame = "g.main:run"\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
    (tmp_path / "g.py").write_text("")
    f = facts_of(tmp_path)
    assert f["test.command"] == "python -m pytest"
    assert f["language.framework"] == "pygame"
    assert f["language.python_version"] == ">=3.11"
    assert f["run.script_game"] == "game (runs g.main:run)"
    assert f["build.install"] == "pip install -e ."
    assert f["language.primary"] == "Python"


def test_other_ecosystems_and_docs(tmp_path: Path):
    (tmp_path / "Cargo.toml").write_text("[package]\nname='x'\n")
    (tmp_path / "Makefile").write_text("build:\n\tcargo build\ntest:\n\tcargo test\nX := 1\n.PHONY: build\n")
    (tmp_path / "project.godot").write_text("")
    (tmp_path / "Dockerfile").write_text("FROM rust")
    (tmp_path / "fly.toml").write_text("")
    wf = tmp_path / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "ci.yml").write_text("on: push")
    (wf / "release.yml").write_text("jobs:\n  deploy:\n")
    (tmp_path / "README.md").write_text("# Game\n\nA small space shooter.\n\nMore text.")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "setup.md").write_text("")
    (tmp_path / ".env.example").write_text("API_KEY=\nPORT=8080\n")
    f = facts_of(tmp_path)
    assert f["build.command"] == "cargo build"
    assert f["build.make_targets"] == "make build, make test"
    assert f["language.engine"].startswith("Godot")
    assert f["deploy.target"] == "Fly.io (fly.toml)"
    assert f["deploy.ci"] == "GitHub Actions workflows: ci.yml, release.yml"
    assert "release.yml" in f["deploy.workflow_release"]
    assert f["overview.summary"] == "A small space shooter."
    assert f["location.docs"] == "Developer docs: docs/setup.md"
    assert f["run.env_vars"].endswith("API_KEY, PORT")


def test_skips_dependency_folders(tmp_path: Path):
    (tmp_path / "node_modules" / "x").mkdir(parents=True)
    for i in range(20):
        (tmp_path / "node_modules" / "x" / f"{i}.js").write_text("")
    (tmp_path / "main.py").write_text("")
    assert facts_of(tmp_path)["language.primary"] == "Python"


def test_scan_saves_as_scanner_and_rescan_is_unchanged(tmp_path: Path):
    (tmp_path / "go.mod").write_text("module x")
    conn = db.connect(":memory:")
    first = scanner.scan(conn, tmp_path)
    assert first["saved"] >= 2
    again = scanner.scan(conn, tmp_path)
    assert again["saved"] == 0 and again["updated"] == 0
    assert all(f.source == "scanner" for f in store.find_facts(conn, limit=50))


def test_scan_never_overrides_claude(tmp_path: Path):
    (tmp_path / "go.mod").write_text("module x")
    conn = db.connect(":memory:")
    store.record_fact(conn, "test", "command", "go test -race ./...")
    scanner.scan(conn, tmp_path)
    assert store.find_facts(conn, category="test")[0].value == "go test -race ./..."


def test_is_project(tmp_path: Path):
    assert not scanner.is_project(tmp_path)
    (tmp_path / "go.mod").write_text("")
    assert scanner.is_project(tmp_path)


def test_broken_files_do_not_crash(tmp_path: Path):
    (tmp_path / "package.json").write_text("{not json")
    (tmp_path / "pyproject.toml").write_text("[[[")
    f = facts_of(tmp_path)
    assert "gotcha.package_json" in f


def test_docs_in_odd_places_and_quote_readme(tmp_path: Path):
    (tmp_path / "README.md").write_text("# G\n\n> Notice: made with tools.\n\nA war game set in the future.\n")
    (tmp_path / "PORTING.md").write_text("")
    (tmp_path / "agent documentation").mkdir()
    (tmp_path / "agent documentation" / "bugs.md").write_text("")
    (tmp_path / "main.nvgt").write_text("")
    f = facts_of(tmp_path)
    assert f["overview.summary"] == "A war game set in the future."
    assert f["location.docs"] == "Developer docs: PORTING.md, agent documentation/bugs.md"
    assert f["language.primary"] == "NVGT (AngelScript)"


def test_home_folder_is_never_a_project(monkeypatch, tmp_path: Path):
    (tmp_path / "package.json").write_text("{}")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    assert not scanner.is_project(tmp_path)


def test_plain_text_readme_skips_notice_and_title(tmp_path: Path):
    (tmp_path / "readme.txt").write_text(
        "AI-generated code notice: This project's code was written with AI coding tools.\n\n"
        "Order Up\nAn audio cooking rush for screen reader users. Keyboard only.\n\nTo play, run it.\n")
    f = facts_of(tmp_path)
    assert f["overview.summary"] == "An audio cooking rush for screen reader users. Keyboard only."


def test_markdown_readme_skips_link_line_and_heading(tmp_path: Path):
    (tmp_path / "README.md").write_text(
        "# The Toolkit\n[Website](https://example.invalid)\n\n"
        "## What is it?\nAn audio game engine.\n")
    (tmp_path / "license.md").write_text("")
    (tmp_path / "CONTRIBUTING.md").write_text("")
    f = facts_of(tmp_path)
    assert f["overview.summary"] == "An audio game engine."
    assert f["location.docs"] == "Developer docs: CONTRIBUTING.md"
