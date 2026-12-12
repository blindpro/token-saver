# Token Saver

Token Saver gives Claude a small, local "project memory" so it does not have to rediscover the same facts about a project at the start of every session.

## The problem

When a new Claude Code session starts in a project, Claude usually spends a lot of tokens on overhead before doing the actual task:

- Listing folders and reading files to figure out what the project is.
- Working out what language and framework it uses.
- Finding out how to install dependencies, build, test, run and deploy it.
- Re-learning conventions and gotchas that were already discovered in an earlier session.

All of that is repeated every session, and none of it is the work the user asked for.

## The idea

1. Store those facts once, in a local SQLite database, shaped as a small knowledge graph.
2. Expose the database to Claude through an MCP server with a handful of tools, such as "give me the project overview" or "how do I run the tests?".
3. Let Claude add and correct facts as it works, so the knowledge improves over time.
4. Track which file each fact came from, so when that file changes the fact is flagged as possibly out of date instead of silently being wrong.
5. Ship a short skill (instructions) that tells Claude when to ask the database and when to write back to it.

A cheap, non-AI scanner fills in the obvious facts (language, package manager, build scripts) by reading well-known files like package.json or pyproject.toml, so Claude does not have to spend tokens on that either.

## Documents

Read them in this order:

1. docs/goals.md: what success looks like and how we will measure token savings.
2. docs/architecture.md: the pieces and how they fit together.
3. docs/data-model.md: the SQLite schema, explained for someone new to databases.
4. docs/mcp-server.md: the tools Claude will call, with inputs and outputs.
5. docs/scanner.md: how facts are detected automatically without spending tokens.
6. docs/skill.md: the skill that teaches Claude to use the server well, with a draft.
7. docs/staleness.md: how we keep facts from going out of date.
8. docs/roadmap.md: the build plan, phase by phase.
9. docs/decisions.md: choices made and why, including alternatives that were considered.
10. docs/findings.md: results of live tests and what they changed.
11. docs/systems.md: how feature areas are stored and looked up.

## Status

Built so far: the knowledge store, the scanner, the session start hook, the token-saver command line tool, systems (feature areas with their files and a summary), and the MCP server. Live tests are in tests/live, with results in docs/findings.md.

## Setup

1. Create a virtual environment in this folder: python -m venv .venv
2. Install Token Saver into it: .venv/Scripts/python -m pip install -e ".[dev]"
3. Run the tests: .venv/Scripts/python -m pytest
4. Register the server with Claude Code for all your projects, giving the full path to the virtual environment's Python:

       claude mcp add --scope user token-saver -- "<path to this folder>/.venv/Scripts/python.exe" -m token_saver.server

   The server works out which project it is in from the folder Claude Code was started in.

5. Add the session start hook to your Claude Code settings (the settings.json file in the .claude folder of your home folder), again with the full path to the virtual environment's Python:

       "hooks": {"SessionStart": [{"hooks": [{"type": "command",
         "command": "\"<path to this folder>/.venv/Scripts/python.exe\" -m token_saver.hook"}]}]}

## Installed on this computer

As of 2026-12-12, Token Saver is set up for all projects on this computer: the MCP server is registered with claude mcp add at user scope, and the session start hook is in the settings.json file in the .claude folder of the home folder. Both run this folder's .venv Python, so keep the virtual environment in place. To turn it off, remove the hook from that settings file and run: claude mcp remove --scope user token-saver

## Command line

The hook tells Claude about these, and you can use them yourself too. Run them from inside a project:

- token-saver overview
- token-saver find WORDS
- token-saver add CATEGORY KEY "VALUE"
- token-saver system NAME "SUMMARY" FILES
- token-saver verify ID confirmed or wrong
- token-saver scan
