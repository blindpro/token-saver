# Scanner

The scanner is the biggest token saver of all, because it finds the basic facts using ordinary code, at zero token cost. Claude then only needs to fill in what code cannot figure out.

## How it works

The scanner is a set of small detectors. Each one looks for specific files in the project root (and a few common subfolders), reads them, and returns facts. Every fact records which file it came from and that file's fingerprint.

## Detectors for version 1

Python:
- pyproject.toml: project name, Python version, build backend, scripts, test tool (pytest settings), tool names like ruff or black.
- requirements.txt, setup.py, Pipfile, poetry.lock, uv.lock: package manager in use.
- manage.py suggests Django. A FastAPI or Flask import in the main module suggests those.

Node and JavaScript:
- package.json: name, scripts (build, test, dev, start, lint, check, deploy, and a quick check such as test:quick or test:unit), main framework from dependencies (react, next, vue, express and so on), and the engines field. The deploy script is left out when the project's CLAUDE.md mentions deploying, and is otherwise labelled as not replacing the project's own deploy steps.
- Lockfile type tells the package manager: package-lock.json for npm, pnpm-lock.yaml for pnpm, yarn.lock for yarn, bun.lockb for bun.
- tsconfig.json means TypeScript.

Others:
- Cargo.toml for Rust (cargo build, cargo test).
- go.mod for Go (go build ./..., go test ./...).
- .csproj or .sln files for .NET (dotnet build, dotnet test).
- pom.xml for Maven, build.gradle for Gradle.
- Makefile: list of targets.

Build, run and deploy:
- Dockerfile and compose files: services, ports, base image.
- .github/workflows/*.yml: job names, which branches trigger them, deploy steps and targets.
- .gitlab-ci.yml, similar.
- Files like vercel.json, netlify.toml, fly.toml, app.yaml, serverless.yml, and Terraform folders point to the deploy target.

Documentation:
- The first paragraph of README.md as the overview summary, trimmed.
- Whether CLAUDE.md exists, so we do not duplicate what it already says.

Languages overall:
- Count files by extension (ignoring folders like node_modules, .venv, dist, build and anything in .gitignore) to find the primary and secondary languages.

## Rules

1. Scanner facts never overwrite facts from Claude or the user. If they disagree, both are kept and the scanner's is flagged, so Claude can decide.
2. The scanner is fast. It reads only a known list of files, plus one walk of the folder tree for counting extensions, with a cap on the number of files.
3. Each detector is its own small file with its own tests, so adding a new language is easy and cannot break the others.
4. When it re-runs, it compares file fingerprints first and only re-reads files that changed.

## As built (phase 3)

The scanner is one file, src/token_saver/scanner.py, with one function per detector: languages, Python, Node, other build systems (Rust, Go, .NET, Maven, Gradle, CMake, Make), game engines (Godot, Unity, Unreal, LÖVE), Docker, CI and deploy targets, and docs. Game frameworks such as pygame, Phaser, three.js and PixiJS are recognized as frameworks.

It runs from the session start hook every time a session starts, which takes well under a second, and on demand with the scan command or the rescan MCP tool. The hook only creates a database in a folder that looks like a project (it has .git or a known project file), so starting Claude in the home folder creates nothing.
