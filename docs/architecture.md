# Architecture

## The pieces

There are five pieces. Only the first two are needed for a working first version.

1. The knowledge store: one SQLite database file per project. Described in data-model.md.
2. The MCP server: a small Python program that Claude Code starts in the background. It opens the database and offers tools Claude can call. Described in mcp-server.md.
3. The scanner: plain Python code, no AI, that reads well-known project files and fills in obvious facts. Described in scanner.md.
4. The skill: a markdown file with instructions for Claude on when and how to use the tools. Described in skill.md.
5. An optional session start hook: a Claude Code hook that prints a very short project summary at the start of each session, so Claude gets the basics without even making a tool call.

## How a session flows

1. The user opens Claude Code in a project folder.
2. Claude Code starts the Token Saver MCP server, which finds the project root (the folder containing .git, or the current folder) and opens or creates the database at .token_saver/knowledge.db inside it.
3. If the database is new, or key files changed since the last scan, the server runs the scanner. This is fast and costs no tokens.
4. Optionally, the session start hook injects a summary of about 10 to 20 lines: language, how to build, how to test, top gotchas.
5. When Claude needs something, for example how to run the tests, it calls a tool such as get_facts with the topic "test" instead of reading package.json, the CI config and the README.
6. When Claude learns something new, for example that the tests need a running Docker container, it calls record_fact. Next session, that knowledge is already there.
7. If a fact's source file has changed, the answer comes back marked as possibly stale, and Claude verifies it and updates or removes it.

## Where the data lives

Default: a folder named .token_saver in the project root, holding knowledge.db.

- It should be added to .gitignore by default, because it is personal working memory and can contain machine-specific details.
- A later option could export the facts to a plain text file that a team commits and shares.

An alternative is one global database in the user's home folder, keyed by project path. That is better for questions across projects but breaks when a project folder is moved. We start with one database per project because it is simpler to reason about and to delete.

## Technology

- Language: Python 3.11 or later. It has SQLite built in (the sqlite3 module), so there is no database server to install.
- MCP: the official MCP Python SDK (the package named mcp), using its FastMCP helper, which turns ordinary Python functions into MCP tools.
- Transport: stdio, which is how Claude Code talks to local MCP servers. Claude Code starts the program and talks to it over standard input and output.
- Packaging: a pyproject.toml so it can be installed with pip or run with uvx.

Registering with Claude Code will look roughly like this, run once:

    claude mcp add token-saver -- python -m token_saver.server

## Proposed folder layout

    token_saver/
      README.md
      pyproject.toml
      docs/                 the design documents
      src/token_saver/
        server.py           MCP server and tool definitions
        db.py               opening the database, schema, migrations
        store.py            read and write functions for facts and links
        scanner/
          __init__.py       runs all detectors
          python.py         pyproject, requirements, setup.py
          node.py           package.json, lockfiles
          rust.py, go.py, dotnet.py, java.py
          docker.py         Dockerfile, compose files
          ci.py             GitHub Actions, GitLab CI
        staleness.py        file hashing and stale checks
        hook.py             session start summary
      skill/
        SKILL.md            the skill for Claude
      tests/
