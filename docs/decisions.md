# Decisions and alternatives

## Why not just use CLAUDE.md?

CLAUDE.md is a file Claude Code loads automatically at the start of every session, and it already solves part of this problem. It is the honest baseline to beat. Its limits:

- The whole file is loaded every time, whether relevant or not. A large CLAUDE.md costs tokens on every request.
- It does not know when it is out of date.
- Claude does not reliably keep it updated, and edits to it are larger and riskier than recording one fact.
- It is not searchable by topic.

Token Saver's angle: load only what is asked for, track staleness, fill the basics automatically, and make small updates cheap. The two can work together: a one-line CLAUDE.md mention pointing to Token Saver, and an import from CLAUDE.md into the database.

## Why not Claude Code's built-in memory?

Claude Code has its own memory files. Like CLAUDE.md, they are text loaded into context and have no notion of staleness or structured lookup. Same reasoning as above.

## Existing projects

Other people have built MCP memory and knowledge graph servers, including a reference "memory" server in the official MCP servers collection that stores entities and relations in a file. Before writing much code, it is worth spending an hour looking at a few of them to borrow good ideas. What makes this project different is its narrow focus: project setup knowledge, an automatic scanner, and staleness tracking tied to source files.

## SQLite over a graph database

Covered in data-model.md: no server, built into Python, one file, plenty fast for this size, and graph-shaped data fits in an entities table plus a links table.

## Python over TypeScript

Both have official MCP SDKs. Python was chosen for the built-in sqlite3 module and good TOML parsing in the standard library (tomllib), which the scanner needs for pyproject.toml and Cargo.toml. TypeScript would be equally valid.

## One database per project

Simpler to understand, move with the project, and delete. A global database is a possible later option.

## Plain text answers over JSON

JSON spends tokens on quotes, braces and repeated key names. Short text lines carry the same information in fewer tokens and are just as easy for Claude to read.

## Open questions

1. Should the database be committed to git so a team shares it? Version 1 says no. An exported markdown file might be the better thing to share.
2. Should the session start summary be on by default? It saves a tool call but costs tokens even when the session does not need it. Decide after measuring.
3. How much should Claude be encouraged to record? Too little and the database is useless; too much and it becomes noise. Tune with real use.
