# Token Saver

Token Saver gives Claude a small, local "project memory" so it does not have to rediscover the same facts about a project at the start of every session.

**Token Saver is still being tested.** Early results are encouraging but not proven, and help is very welcome: please run the tests on your own setup and send a pull request with anything that improves it. See "Help test it" below.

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

Results so far come from a small number of runs on a few projects. On the two small example games it ranged from costing more to saving about 13 percent. On one larger game it saved about 8 percent on average, and in a single run on another it saved about 20 percent. Runs vary a lot, so more testing is needed.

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

To turn it off, remove the hook from that settings file and run: claude mcp remove --scope user token-saver

These paths are for Windows. On Mac or Linux, use .venv/bin/python instead of .venv/Scripts/python.exe.

## Command line

The hook tells Claude about these, and you can use them yourself too. Run them from inside a project:

- token-saver overview
- token-saver find WORDS
- token-saver add CATEGORY KEY "VALUE"
- token-saver system NAME "SUMMARY" FILES
- token-saver verify ID confirmed or wrong
- token-saver scan

## Help test it

Test reports, bug fixes and improvements are all welcome, including results where Token Saver made things worse.

1. Fork this repository and follow the setup steps above.
2. Run the unit tests. They are free and take a few seconds: .venv/Scripts/python -m pytest
3. Run a live comparison, if you can. It runs the same tasks in Claude Code with and without Token Saver, on copies of an example game:

       .venv/Scripts/python tests/live/run_live.py --game arena-long --workdir <an empty scratch folder>

   On Windows, keep the scratch folder's path short, such as C:\tslive: projects with deep folders can otherwise go past the Windows path length limit.

   This uses your own Claude usage or credit. Add --repeats 3 for a more reliable result. Each session is capped at 1 dollar by default, which you can change with --budget.

4. Open a pull request with your change, what you tested, and the report from tests/live/results.

The games dungeon, arena and arena-long are included. The series named wftf, bat and bat-revisit use private games, so they only run on the author's computer. The order-up series uses another private game, and runs only when the ORDER_UP_DIR environment variable names its folder. To test a project of your own, add a series for it in tests/live/run_live.py.

Before sharing results, read them through: they include parts of Claude's answers about the project, and your local folder paths. Results for series with a "source" folder go to tests/live/results/private, which git ignores.

Most useful right now:

- Repeat runs, to separate real savings from luck.
- Runs on larger projects and in languages other than JavaScript, Python and NVGT.
- Runs on Mac and Linux.
- Checks that answers are as good with Token Saver as without it, not only cheaper.

## License

MIT. See the LICENSE file.
