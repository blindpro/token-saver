# Roadmap

Status: phases 0 to 4 are done. Phase 5 is in progress: live tests have run twice (see findings.md). Systems were added beyond the original plan (see systems.md).

Each phase ends with something that works and can be tried.

## Phase 0: setup

1. Create pyproject.toml, the src/token_saver package and a tests folder.
2. Add pytest and set up a simple test run.
3. Add .gitignore entries, including .token_saver.

## Phase 1: the knowledge store

1. Write db.py: open or create the database, create the tables from data-model.md, store the schema version.
2. Write store.py: add, update, find and delete facts; add entities and links; text search.
3. Write tests for all of it using a temporary database.

Done when: facts can be saved and found again from a small Python script.

## Phase 2: the MCP server

1. Write server.py with the six tools from mcp-server.md.
2. Keep answers in the compact text format.
3. Register it with Claude Code and try it by hand: ask Claude to record a fact, open a new session, and ask about it.

Done when: a fact recorded in one Claude Code session is available in the next one.

## Phase 3: the scanner

1. Write the detectors for Python, Node, and the language file count first.
2. Then Docker, GitHub Actions, and Makefile.
3. Then Rust, Go, .NET and Java.
4. Run the scanner automatically when the server starts on a new or changed project.
5. Test each detector against small sample projects kept in tests/fixtures.

Done when: opening a fresh project gives a useful get_overview without Claude reading any files.

## Phase 4: staleness

1. Store fingerprints with facts, check them on read, and label stale facts.
2. Implement verify_fact.
3. Test by editing a fixture's package.json and checking the fact is flagged.

## Phase 5: the skill and measurement

1. Write skill/SKILL.md from the draft in skill.md, plus the short server instructions.
2. Add the one-line pointer to the personal CLAUDE.md, by hand at first, then with a token-saver setup command that adds it only if missing.
3. Run the live measurement plan in goals.md: small example game projects, several separate sessions each, with and without Token Saver.
4. Adjust tool descriptions, answer formats and the skill based on the results.

## Phase 6: optional extras

- Session start hook that injects a short summary automatically.
- A hook that confirms or corrects command facts based on real command results.
- Export to markdown, and import from an existing CLAUDE.md.
- A small command line tool to view and edit facts by hand, such as token-saver list and token-saver forget.
- Packaging as a Claude Code plugin, bundling the server, the skill and the hook together for a one-step install.
