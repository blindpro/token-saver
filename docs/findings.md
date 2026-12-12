# Findings from live tests

## Run 1: 2026-12-12, dungeon game, Sonnet

Raw numbers are in tests/live/results/20261212-112159.md. Three sessions per condition, one run only, so the numbers are noisy.

Totals across the three sessions:

- Without Token Saver: 297,565 tokens, 11 turns, 0.18 dollars.
- With Token Saver: 364,789 tokens, 18 turns, 0.27 dollars.

All six sessions completed their tasks and left the tests passing. Token Saver cost about 50 percent more in dollars on this project.

Only one fact was recorded: the test command with the DUNGEON_DATA_DIR variable. The with sessions also discovered that PYTHONPATH must be set to src for running the game, and did not record it.

## What this tells us

1. Every tool call is a turn, and every turn re-sends the whole conversation so far. In these sessions that is roughly 20,000 to 30,000 tokens per turn, mostly Claude Code's own system prompt and tool list (cheap cache reads, but not free). So a get_overview call costs about as much as reading a file. It only pays off when it replaces several reads or commands.
2. The example game is too small. Without Token Saver, Claude oriented itself in one or two turns by reading CONTRIBUTING.md. There was almost nothing to save, and Token Saver added turns: the overview call, and the record_fact calls.
3. The first session with Token Saver wrote far more to the cache (28,652 against 11,576 tokens), which is the cost of the extra tool definitions, server instructions and extra turns.
4. In session 3, Claude still consulted CONTRIBUTING.md even though the fact was stored. It does not yet trust the stored fact enough to skip checking.
5. The 680 tokens of tool definitions are small next to the per-turn cost. The number of turns is what matters.

## Changes this suggests

1. Deliver the overview without a turn. A Claude Code SessionStart hook can put the overview into the context at the start of the session, with no tool call. This moves the hook from "optional extra" to the main delivery path, and get_overview becomes a fallback.
2. Make recording ride along with other work. The skill should tell Claude to record facts in the same turn as other tool calls (Claude can call several tools at once), or at the end in one batch, never as separate turns. A record_facts tool that takes several facts at once would help.
3. Have the overview say plainly that its facts can be acted on directly, unless marked possibly stale, so Claude stops re-checking them.
4. Test on bigger projects, where orientation takes many turns: several modules, a build step, Docker, CI, and instructions spread across files. That is where savings should appear.
5. Log which tools each session called (stream-json output), so we can see the behavior and not just the totals.
6. Run each series more than once, to separate real differences from noise.

## Run 2: 2026-12-12, arena game, Sonnet

Raw numbers are in tests/live/results/20261212-112618.md. This run used the session start hook, the batch record_facts tool and the trust note. The arena game needs two setup steps (build the assets, copy the config) described in three separate docs files.

Totals across the three sessions:

- Without Token Saver: 448,764 tokens, 15 turns, 0.28 dollars.
- With Token Saver: 415,641 tokens, 14 turns, 0.25 dollars.

All six sessions completed their tasks with the tests passing. Token Saver was about 13 percent cheaper in dollars overall.

Per session, in dollars, without then with:

1. Session 1, add a shield: 0.103 then 0.111. The with session paid extra to load and call record_facts.
2. Session 2, package for release: 0.101 then 0.068. The stored setup fact let Claude skip the docs.
3. Session 3, add a potion: 0.079 then 0.068.

One fact was recorded, a good one: the two setup steps needed before testing.

## What run 2 tells us

1. The pattern we hoped for appeared: the first session pays a little to learn and record, later sessions are cheaper. With more sessions per project, the savings should grow, since the cost is paid once.
2. Recording cost a ToolSearch turn. Claude Code does not load MCP tool definitions up front; it looks them up when first needed, which takes a turn. Options to investigate: a setting to always load this server's tools, or recording through a small command line tool that Claude calls with Bash in the same turn as its other commands, avoiding the lookup.
3. One run each is still noisy. The without session 2 also bumped the version number while the with session did not, so the tasks were not done identically.

## Next steps

1. Look into avoiding the ToolSearch turn when recording.
2. Run longer series (five or more sessions per project) and repeat each series two or three times, when usage allows.
3. Build the scanner, so that even session 1 starts with the basic facts.
