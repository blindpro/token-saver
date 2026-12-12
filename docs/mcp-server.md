# MCP server

## What MCP is, briefly

MCP (Model Context Protocol) is a standard way for Claude to use outside tools. An MCP server is a program that says "here are my tools, their names, descriptions and inputs". Claude reads that list and can call the tools during a conversation. Claude Code starts local MCP servers for you and talks to them over standard input and output.

## Design rules for the tools

1. Few tools. Every tool's name, description and input schema is sent to Claude with every request, so each one costs tokens even when unused. Target 6.
2. Short descriptions. One or two sentences each.
3. Compact answers. Return short plain text lines, not large JSON. For example: "build: pnpm build (scanner, package.json, verified 2 days ago)".
4. Never dump everything. Every read tool has a limit and returns the most relevant facts first.
5. Mark doubt clearly. Facts whose source file changed are prefixed with "possibly stale" so Claude knows to check.

## Tools

### get_overview

The first call in a session. Returns a summary of about 15 lines: what the project is, language and framework, how to install, build, test, run and deploy, and the top gotchas.

- Inputs: none.
- Output: plain text summary, plus a line saying how many more facts exist and which categories they are in.

### get_facts

Look up facts by category, by entity, or by free text search.

- Inputs: category (optional, for example test), entity (optional, for example "api"), query (optional free text, for example "migration"), limit (optional, default 10).
- Output: matching facts, one per line, best first, each with its source and whether it might be stale.

### record_fact

Add a new fact, or update an existing one with the same entity, category and key.

- Inputs: category, key, value, entity (optional, defaults to the project itself), source_file (optional), confidence (optional).
- Output: "saved" or "updated", plus the fact id.
- If source_file is given, the server computes its fingerprint itself, so staleness tracking works for facts Claude records too.

### verify_fact

Mark a fact as confirmed, for example after a build command really succeeded. Or mark it wrong.

- Inputs: fact_id, outcome (confirmed or wrong), correction (optional new value).
- Output: the updated fact.
- Confirmed facts get a fresh verified_at and higher confidence. Wrong facts are replaced with the correction, or deleted if none is given.

### link_entities

Record a relationship, such as "api depends_on postgres".

- Inputs: from_entity, relation, to_entity, note (optional). Entities that do not exist yet are created.
- Output: confirmation.

### rescan

Run the scanner again, for example after a large change such as switching package manager.

- Inputs: none.
- Output: a short list of what was added, changed or flagged as stale.

## Possible later tools

- get_related: walk the graph from one entity, for example "what does the api service depend on?". Can be folded into get_facts at first.
- forget: delete facts in bulk. verify_fact with outcome wrong covers the single case.
- export: write all facts to a markdown file for review or sharing.

## As built (phase 2)

The server is in src/token_saver/server.py. Notes from building it:

- The MCP Python library is now at version 2, where the FastMCP helper was renamed to MCPServer. The idea is the same.
- rescan is left out until the scanner exists in phase 3, so Claude does not pay for a tool that does nothing.
- record_fact has a from_user option, for facts the user stated directly, which rank highest.
- Tools return plain text only (structured output turned off), so answers are not sent twice.
- All five tool definitions together are about 2,700 characters, roughly 680 tokens per request. The test named test_real_server_over_stdio prints this number, so it can be watched as tools are tuned.
- Each call opens the database fresh, which is cheap and safe if calls run on different threads.

## Original sketch

Using the FastMCP helper from the official Python SDK, each tool is a plain function:

    from mcp.server.fastmcp import FastMCP
    from token_saver import store

    mcp = FastMCP("token-saver")

    @mcp.tool()
    def get_facts(category: str | None = None, entity: str | None = None,
                  query: str | None = None, limit: int = 10) -> str:
        """Look up stored project facts by category, entity or text search."""
        rows = store.find_facts(category, entity, query, limit)
        return store.format_lines(rows)

    if __name__ == "__main__":
        mcp.run()

The function's docstring becomes the tool description and its type hints become the input schema, so keeping docstrings short directly saves tokens.

## Resources and prompts

MCP also supports resources (readable documents) and prompts (templates). They are not needed for version 1. A resource holding the overview could be considered later.
