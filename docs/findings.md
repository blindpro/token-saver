# Findings from live tests

Raw results for runs 4 to 9 are not published, because they quote code from private games. The scores are all here.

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

## Run 3: 2026-12-12, arena game, six sessions, Sonnet

Raw numbers are in tests/live/results/20261212-113629.md. This run used the scanner, the command line tool through Bash (no MCP server), systems, and the session start hook.

Totals across the six sessions:

- Without Token Saver: 702,344 tokens, 25 turns, 0.471 dollars.
- With Token Saver: 711,170 tokens, 27 turns, 0.475 dollars.

A tie overall. All twelve sessions finished with the tests passing.

Per session, in dollars, without then with:

1. Add a shield: 0.094 then 0.102.
2. How does combat work: 0.060 then 0.082. The with session read four files and then saved a combat system, which cost extra turns.
3. Package for release: 0.090 then 0.097. The with session also found and reported a real bug (the released zip cannot find its config) and recorded it, so it did more work.
4. Add a potion: 0.085 then 0.072.
5. Add a dragon: 0.087 then 0.074.
6. Where is damage calculated: 0.055 then 0.047, in 2 turns against 3, using the saved system.

Sessions 1 to 3 (learning): 0.244 without, 0.281 with. Sessions 4 to 6 (using what was learned): 0.227 without, 0.194 with, about 15 percent cheaper.

## What run 3 tells us

1. The shape is consistent across runs: learning costs a little up front, later sessions are about 15 percent cheaper.
2. Break-even needs either more sessions or a bigger project. On this small game, Claude without Token Saver answers "how does combat work" in 3 turns, so there is little to save. On a real project with hundreds of files, finding a system takes many more turns, and the saving per lookup should be much larger.
3. Saving costs a turn when there is nothing to batch it with. For a pure question (session 2), the save command could not ride along with other work. Ideas: tell Claude to save only when it had to search hard (several turns), or to put the save in the same Bash call as its last read.
4. The scanner facts and the setup gotcha were used; nobody re-read the setup docs in sessions 4 to 6.

## Next steps

1. Test on a real, larger project, ideally one of the user's own, with a series of realistic requests.
2. Tune the guidance on when saving is worth a turn.
3. Repeat runs to measure the noise, now that there is a reliable pattern to confirm.

## Run 4: 2026-12-12, War from the Future (a real NVGT game), six sessions, Sonnet

Raw numbers are in tests/live/results/private/20261212-115113.md. The project is about 38,000 lines of NVGT code (client and server), copied without sounds and binaries. There are no automated tests, so correctness was judged by reading the answers: all twelve were sensible, and the code changes in both runs were small and in the right places.

Totals across the six sessions:

- Without Token Saver: 970,013 tokens, 46 turns, 0.682 dollars.
- With Token Saver: 1,118,154 tokens, 47 turns, 0.710 dollars.

About 4 percent more expensive with Token Saver: within noise, so effectively a tie again.

Per session, in dollars, without then with:

1. How vehicles work: 0.154 then 0.147. The with session saved a vehicle system.
2. How to compile and run: 0.083 then 0.078. Saved the compile commands.
3. Where store purchases are handled: 0.063 then 0.130. The with session took 8 turns against 3, reading extra code to write a good store summary.
4. Log store purchases: 0.139 then 0.124, 10 turns against 12, helped by the store system.
5. How raids work: 0.156 then 0.131.
6. Vehicles take 10 percent less damage: 0.088 then 0.100. Despite the saved vehicle system, Claude still searched for the damage code, and also compiled the server to check its change.

## What run 4 tells us

1. Claude's own search is already efficient. Even in a 38,000-line project, Grep found the right file and function in one or two calls. A system that only lists files saves little, because finding files is cheap. What costs money is reading code to understand it, and the fixed cost of every turn.
2. Saving can cause extra work. In session 3, being asked to save a system made Claude read more than the question needed, to write a better summary. That one session cost more than all the savings elsewhere.
3. Setup facts are the clearest win: compile commands, setup steps and gotchas are hard to find, rarely change, and were reused without re-checking in every run.

## What to change

1. Tell Claude to save only what it already learned while doing the task, never to read more in order to save.
2. Make system notes worth more than a Grep: name the key functions and what they do (for example "store_transact in server/wftfserver.nvgt handles buy and sell; negative amount means sell"), so a later session can jump straight to the right function and read less.
3. Keep the scanner, the hook and setup facts, which work. Treat systems as an experiment until a run shows them paying off.
4. Repeat runs. Per-session differences of 20 percent or more happen just from Claude choosing a different path, so single runs cannot show a 10 percent effect reliably.

## Run 5: 2026-12-12, War from the Future, two repeats, new saving guidance

Raw numbers are in tests/live/results/private/20261212-115912.md and 20261212-120230.md. Same six tasks as run 4. Changes since run 4: save only what was already learned, never read more to save, and system summaries name key functions.

Dollars per six-session series:

- Without Token Saver: 0.720 and 0.717, mean 0.719.
- With Token Saver: 0.682 and 0.670, mean 0.676.

About 6 percent cheaper with Token Saver, and in the same direction in both repeats. Across three runs of this series (run 4 included), without averaged 0.706 and with 0.687.

Per session, means of the two repeats, without then with:

1. How vehicles work: 0.141 then 0.155.
2. How to compile and run: 0.091 then 0.067.
3. Where store purchases are handled: 0.098 then 0.063. The run 4 problem is fixed: Claude no longer reads extra code to save a system.
4. Log store purchases: 0.145 then 0.135.
5. How raids work: 0.144 then 0.144.
6. Vehicles take 10 percent less damage: 0.100 then 0.112.

System notes are now good. For example: "store_transact in server/wftfserver.nvgt: all buying (positive amount) and selling (negative); vehicles take a separate branch via deliver_vehicle. Server logging is log_entry(logname, text) in server/includes/logs.nvgt."

## What run 5 tells us

1. The saving-guidance change worked: the session that went badly in run 4 is now one of the cheapest.
2. The gain is small but consistent, about 6 percent on this project.
3. Code-change tasks (sessions 4 and 6) still search and read even with a good system note, because an edit needs the exact lines. Systems help questions more than edits.
4. The compile commands were not saved in either repeat this time. The new "only if it took real effort" rule may now be too strict for setup facts, which are the most valuable kind.

## Ideas for next

1. Say explicitly that setup, build and run commands are always worth saving.
2. Let a system note include the line where each key function starts, and have find show those lines, so an edit can read just that part of the file. Lines drift, so they would need refreshing, for example by having the scanner re-find function names.
3. Run longer series. Savings accumulate per session, while the cost of learning is paid once.

## Run 6: 2026-12-12, War from the Future, live function lines, always save setup

Raw numbers are in tests/live/results/20261212-121006.md. One run only, because of usage limits.

- Without Token Saver: 0.835 dollars, 53 turns.
- With Token Saver: 0.683 dollars, 45 turns.

That is 18 percent cheaper, but this without run was unusually expensive (earlier ones were 0.68 to 0.72), so part of the gap is noise. A fairer summary across all runs of this series:

- Without, four runs: 0.682, 0.720, 0.717, 0.835. Mean 0.739.
- With, since the run 5 saving fix, three runs: 0.682, 0.670, 0.683. Mean 0.678.

About 8 percent cheaper, and the with runs are notably steadier.

Per session, without then with:

1. How vehicles work: 0.157 then 0.153.
2. How to compile and run: 0.107 then 0.085.
3. Where store purchases are handled: 0.159 then 0.111.
4. Log store purchases: 0.132 then 0.101.
5. How raids work: 0.160 then 0.133.
6. Vehicles take 10 percent less damage: 0.121 then 0.100. Claude went from the system lookup straight to reading the right part of the file, with one Grep instead of three.

Setup facts are being saved again: the compile commands, how the client picks a local server, and that deploy_server.bat also uploads the server. The code-change sessions (4 and 6), which gained little before, were the two with the biggest savings this time.

## Where things stand

Across the real project, Token Saver now saves roughly 5 to 10 percent per series of six sessions, with less variation from run to run. The savings come from setup facts and from system notes that name functions with their live line numbers. The scanner and session start hook cost little and are worth keeping.

## Run 7: 2026-12-12, Blind Arena Tournament

Correction, 2026-12-14: this comparison is not valid. The Token Saver hook had been installed for all projects earlier that day, so the without sessions ran it too and saved 10 facts of their own. See run 8.

Raw numbers are in tests/live/results/private/20261212-234321.md. The earlier attempt, 20261212-132538, is not usable: five of the six with sessions hit the usage limit and cost nothing. The report now marks failed sessions and says when totals are not comparable.

- Without Token Saver: 0.835 dollars, 61 turns.
- With Token Saver: 0.804 dollars, 42 turns.

About 4 percent cheaper, with a third fewer turns. Per session, without then with:

1. How matchmaking works: 0.156 then 0.161.
2. How to run checks and deploy: 0.091 then 0.082. The project's own CLAUDE.md already covers this, so there is little to gain.
3. Where weapon damage is calculated: 0.090 then 0.106. A new topic, plus the cost of saving a system note.
4. Log players joining a match: 0.104 then 0.123. No stored fact covered joining, so the lookup was pure overhead.
5. How parties work: 0.209 then 0.131. The matchmaking note already named partyMatch and joinPartyGame: the biggest win.
6. Party size limit 5: 0.186 then 0.200. Both conditions spent most of the cost running the full checks (200 and 326 seconds).

## Lessons

1. Savings come only when a later session revisits a topic. Four of the six prompts were new topics, each paying to learn and save.
2. A find that comes back empty is a wasted turn. It is cheap, but on a project with a good CLAUDE.md it adds up.
3. Each system also creates one location fact per file. These repeat what the system note already says and pad the fact count.
4. The session start context is small, about 2.7 kilobytes, so it is not where the cost goes.
5. Code changes are dominated by verification. The quick check fact was saved but session 6 still ran the full checks.

## Changes after run 7, not yet measured

1. A new live series, bat-revisit: eight sessions on Blind Arena Tournament that come back to matchmaking, damage and parties.
2. When the project has its own CLAUDE.md, the session start text says to answer from it without a find and never to save what it already states.
3. Claude is told to use find only when a listed system or fact could cover the question. The overview now says when no systems are saved yet.
4. A system's files no longer count as separate facts in the overview, and the live report shows them on the system's line.
5. Claude is told to save the fastest check for a small change as test.quick and to run that after small changes, keeping the full checks for when the user asks or before a deploy.

## Run 8: 2026-12-14, Blind Arena Tournament, first valid comparison

Raw numbers are in tests/live/results/private/20261214-203658.md. The runner now leaves out the user's own settings in both conditions, and stops if a Token Saver database appears in the without copy. One run only.

- Without Token Saver: 0.862 dollars, 1,415,758 tokens, 62 turns.
- With Token Saver: 0.693 dollars, 1,034,666 tokens, 48 turns.

About 20 percent cheaper. Per session, without then with:

1. How matchmaking works: 0.196 then 0.143. Nothing had been learned yet, so most of this gap is probably noise.
2. How to run checks and deploy: 0.078 then 0.042. The with answer left out the quick check option.
3. Where weapon damage is calculated: 0.078 then 0.090. No damage note was saved.
4. Log players joining a match: 0.150 then 0.118.
5. How parties work: 0.140 then 0.108.
6. Party size limit 5: 0.219 then 0.193, and 230 seconds then 32. The with session ran one targeted check; the without session ran the full checks. They also made different changes: without raised MAX_PLAYERS for matches too, with added a separate MAX_PARTY.

One saved fact was poor: test.quick was stored as a syntax check only, although the project has npm run check -- --quick and targeted checks such as tools/check_parties.js.

## Changes after run 8, not yet measured

1. The scanner picks up check and deploy scripts from package.json, and a quick check if the project names one.
2. Claude is told that test.quick must test behaviour, to prefer the project's own quick check, and never to save a syntax-only check.

## Run 9: 2026-12-14, Blind Arena Tournament, after the check and deploy changes

Raw numbers are in tests/live/results/private/20261214-205129.md. One run.

- Without Token Saver: 0.817 dollars, 1,287,643 tokens, 57 turns.
- With Token Saver: 0.596 dollars, 843,539 tokens, 39 turns.

About 27 percent cheaper. Mean of runs 8 and 9: 0.840 without, 0.645 with, about 23 percent cheaper. Per session, without then with:

1. How matchmaking works: 0.168 then 0.103. Nothing had been learned yet.
2. How to run checks and deploy: 0.064 then 0.029, with no tool calls. The answer was worse: it gave npm run deploy from the new scanner fact, though the project's CLAUDE.md says to use deploy.bat, which also runs the checks.
3. Where weapon damage is calculated: 0.080 then 0.092. A damage note was saved this time.
4. Log players joining a match: 0.156 then 0.084. The with change was worse: it logs before a round start that can switch the mode, so some joins show the old mode.
5. How parties work: 0.153 then 0.141.
6. Party size limit 5: 0.196 then 0.147, and 216 seconds then 25.

About half of the saving came from sessions 2 and 4, where the answer was worse. No test.quick fact was saved: the bad one did not return, but no good one replaced it.

Fixed after run 9, not yet measured: the scanner leaves out the deploy script when the project's CLAUDE.md mentions deploying, removes one saved by an earlier scan, and otherwise labels it as not replacing the project's own deploy steps.

## Run 10: 2026-12-17, Order Up, an outside tester's game

A community test on Windows, on Order Up, a private NVGT audio cooking game of about 8,700 lines with its docs in a docs folder and no CLAUDE.md. The series is order-up in tests/live/run_live.py. It has eight sessions, and later ones return to earlier topics. Sonnet, one run, no pass check, because the game's full logic test takes about seven minutes. Raw results stay private, because they quote the game's code.

Session 3 asked for a small change, and in both conditions Claude ran the seven-minute logic test and hit the 15-minute session limit. Before this run, that would have stopped the runner and lost the whole series. The runner now records a timed-out session as failed and carries on, and the limit can be set with --timeout. The without session left no cost, so totals leave session 3 out of both conditions:

- Without Token Saver: 0.519 dollars over seven sessions.
- With Token Saver: 0.684 dollars over seven sessions.

About 32 percent more expensive. Per session, without then with:

1. How serving, payment and tips work: 0.120 then 0.197. The learning session: it saved a good serving and payment system.
2. How to compile and run the tests: 0.058 then 0.055.
3. Customers wait 10 percent longer: timed out in both. Both made the same one-line change.
4. How combos are detected and paid: 0.083 then 0.051.
5. How weather changes orders: 0.071 then 0.093. It saved a weather system.
6. Combo bonus pays 2 more coins: 0.079 then 0.147, and 11 seconds then 427. Both made the same one-line change. The with session had test.quick saved as the full seven-minute logic test, was told to run test.quick after a small change, and spent eight Bash calls splitting the test into parallel copies to finish it. The without session did not run the tests.
7. How endless mode decides the game is over: 0.051 then 0.095. The with session saved a system after answering, and its final message was only "I also saved a short note", so in claude -p output the answer itself was lost.
8. Where tips are calculated: 0.057 then 0.046, the only revisit where the stored serving system clearly helped. The answers were equally good.

The answers to sessions 1, 2, 4, 5 and 8 were equally good in both conditions.

Two problems in what was stored:

1. The overview summary was the readme's opening line, "AI-generated code notice: ...". The readme is a plain-text readme.txt, which the markdown rules did not cover.
2. test.quick was the full logic test, which takes about seven minutes, and a saved gotcha said it takes "over 110 seconds".

## Changes after run 10, not yet measured

1. The scanner skips notice lines, such as AI-generated, copyright or license notices, and a plain-text title line when it picks the readme summary.
2. Claude is told never to save a command that takes more than about a minute as test.quick, and to save a slow one as test.full instead.
3. Not yet addressed: saving a fact after answering can push the answer out of the final message, as in session 7.

## Run 11: 2026-12-17, super-nvgt, a private engine fork

A second community test, on a private fork of the NVGT engine: C++ with AngelScript includes, about 2,000 docs pages and a long CLAUDE.md. The series is super-nvgt. It has eight sessions; sessions 5, 7 and 8 return to topics from sessions 1, 3 and 4. Sonnet, one run, no pass check, because a full build and test run is too slow. It ran after the run 10 changes. Raw results stay private.

- Without Token Saver: 0.957 dollars, 1,179,018 tokens, 39 turns.
- With Token Saver: 0.966 dollars, 1,488,600 tokens, 58 turns.

About even. Per session, without then with:

1. How sound_pool positions and cleans up sounds: 0.125 then 0.148. It saved a good sound_pool system.
2. How to build and run the tests: 0.042 then 0.046. Both answered from CLAUDE.md with no tool calls.
3. How compiling to an executable works: 0.107 then 0.136. It saved a compile system naming bundling.cpp.
4. Menu plays the edge sound when a typed letter matches nothing: 0.267 then 0.236. Both made nearly the same change in the same two includes, and updated the docs page and both change logs as CLAUDE.md asks. No system was saved for menus.
5. Where sound_pool updates positions when the listener moves: 0.069 then 0.050. The stored system answered it.
6. How pack files are opened and read: 0.164 then 0.154. It saved a pack system.
7. Where the bundler picks the libraries to copy: 0.080 then 0.087. The compile system named bundling.cpp but not copy_shared_libraries, so Claude searched anyway.
8. How the menu handles first letter navigation: 0.104 then 0.109. Nothing had been saved from session 4, so this revisit could not gain.

The answers were equally good in every session. Session 5 is the only clear win from a stored system. Revisits gain only when the earlier session saved the exact function asked about. The with condition took 19 more turns at about the same cost: Token Saver's lookups and saves were cheap turns, but they did not replace enough reading.

Two scanner problems showed in what was stored:

1. The overview summary was "[Website](https://nvgt.dev)". The fix for run 10 dropped the readme's title line, which exposed the link line under it. Before that fix, the whole paragraph was skipped as a heading.
2. The docs list included license.md and a third-party license file, and stopped at 12 files from doc/src, the published manual, rather than the planning docs.

## Changes after run 11, not yet measured

1. The readme summary skips markdown headings at the start of a paragraph and link-only lines. On super-nvgt it now reads "NVGT is a cross-platform audio game development engine...".
2. The docs list leaves out license, third-party and changelog files.
3. The live runner stops with a plain message when Windows path lengths break the project copy, and the readme says to use a short scratch folder on Windows.

## Run 12: 2026-12-17, super-nvgt again, after saving before answering and function-level find

The same series as run 11, after two changes: Claude is told to save before writing its answer, never after it, and find lists other functions in a system's files whose names match the search. Function tracking also now finds C++ methods defined outside their class, such as pack::open, which it had missed. One run.

- Without Token Saver: 1.045 dollars, 1,311,469 tokens, 63 turns.
- With Token Saver: 0.959 dollars, 1,473,111 tokens, 49 turns.

About 8 percent cheaper, against about even in run 11. The without total moved from 0.957 to 1.045 between runs with nothing changed on that side, so single runs are still noisy. Per session, without then with:

1. How sound_pool positions and cleans up sounds: 0.159 then 0.129.
2. How to build and run the tests: 0.043 then 0.048.
3. How compiling to an executable works: 0.135 then 0.134.
4. Menu edge sound on a failed letter search: 0.233 then 0.275. Both made the same change, with docs and change logs. This time the with session saved a menu system.
5. Where sound_pool updates positions: 0.085 then 0.050, answered from the stored system again.
6. How pack files are opened and read: 0.178 then 0.114.
7. Where the bundler picks the libraries to copy: 0.076 then 0.083. Still no gain.
8. How the menu handles first letter navigation: 0.136 then 0.126, from the menu system saved in session 4.

Every answer was complete in its final message, and the answers were equally good.

Session 7 showed why function-level find did not help yet: it only works once a system is found, and a search for "bundler libraries" found no system. Systems were matched on exact words in their name and summary, and the compile system says bundling.cpp, not bundler.

## Changes after run 12, not yet measured

1. Systems are also matched on their file paths, and when no system matches a word exactly, on its first five letters. "bundler libraries" now finds the compile system.
2. Function matching ignores search words that only picked the system, and lists nothing extra when every word is already in the system. "bundler libraries" now lists copy_shared_libraries first.
3. More filler words, such as "where", "which" and "file", are left out of the search.
