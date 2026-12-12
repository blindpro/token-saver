# The skill

## Do we need one?

Probably yes, but a small one. The MCP tool descriptions say what each tool does. They do not say when to use them, or that Claude should check the database before exploring files, or that it should save what it learns. Without that guidance Claude tends to explore the way it always does and the database goes unused.

There are three places such guidance can live, and they cost different amounts:

1. MCP server instructions: the server can send a short instruction text when it connects. Always loaded, so keep it to two or three sentences.
2. A skill: only a one-line description is always loaded. The full text is read only when relevant, so it can be longer and more detailed. This is the main home for the guidance.
3. A line in a CLAUDE.md file: always loaded, so it is the most reliable nudge at the very start of a session, before Claude has decided whether the skill is relevant.

Plan: a two-sentence server instruction, the skill below, and one pointer line in the user's personal CLAUDE.md.

## The CLAUDE.md pointer

Claude Code reads a personal CLAUDE.md from the .claude folder in the user's home folder in every project. One line there covers every project, new ones included, so nothing has to be edited per project. The line, added once during setup:

    If the token-saver tools are available, call get_overview before exploring a project, and record lasting discoveries with record_fact.

Rules:

1. Only the pointer goes in CLAUDE.md, never the facts themselves. CLAUDE.md is loaded whole on every request and has no staleness tracking, so copying facts into it would undo the point of this project.
2. The skill does not edit a project's own CLAUDE.md on its own. That file is often committed and shared, and teammates without Token Saver would get instructions for tools they do not have. If the user wants a project-level line anyway, the skill offers it and asks first.
3. Setup (by hand for now, later a token-saver setup command or the plugin installer) adds the personal line once, and does nothing if it is already there.

## Draft SKILL.md

    ---
    name: token-saver
    description: Use at the start of work in a project and whenever you need to know how a project is built, tested, run or deployed, what language or framework it uses, or known gotchas. Check the token-saver tools before exploring files, and record what you learn.
    ---

    # Using Token Saver

    Token Saver stores facts about this project from earlier sessions.

    ## Before exploring

    1. Call get_overview once at the start of a task in a project.
    2. Before reading config files or searching to learn how to build, test,
       run or deploy, call get_facts with that category.
    3. Only explore files when the answer is missing, marked possibly stale,
       or not enough for the task.

    ## Trusting answers

    - Facts from the user or recently verified are reliable.
    - Facts marked possibly stale: check the source file named in the answer,
       then call verify_fact with confirmed, or wrong plus a correction.
    - If a stored command fails, find the right one, then call verify_fact
       with wrong and the correction.

    ## Recording what you learn

    Record a fact with record_fact when you discover something that:
    - took real effort to find (more than a couple of file reads or a failed attempt),
    - will still be true next session, and
    - is about the project, not about the current task.

    Good: "integration tests need Docker running", "deploy happens on push
    to main via deploy.yml", "use pnpm, not npm".
    Not useful: what you changed today, a specific bug you fixed, anything
    already in CLAUDE.md, the content of individual functions.

    Never copy facts into CLAUDE.md. Do not edit a project's CLAUDE.md
    unless the user agrees.

    Keep each value to one short sentence. Pass source_file when the fact
    came from a file. After a stored command works, call verify_fact with
    confirmed.

## Things to test with the skill

- Does Claude actually call get_overview first, or does it still list files?
- Does it record too much, filling the database with noise? If so, tighten the "recording" rules.
- Does it record too little? If so, add examples.
- Does the skill description trigger in the right situations?

## Update after live tests: commands instead of tools

Live run 2 showed that the first MCP tool call in a session costs an extra turn, because Claude Code looks tool definitions up before using them. So the main path is now:

1. The session start hook runs the scanner and prints the overview, plus a short list of commands.
2. Claude runs the token-saver command line tool through Bash (find, add, system, verify), batched with its other commands. Bash is always loaded, so there is no lookup turn.
3. The MCP server stays available as an alternative, for clients without hooks.

The skill and the CLAUDE.md pointer should therefore name the commands, not the MCP tools.

## Update after live run 4: when to save

- Save only what was already learned while doing the task, and only if it took real effort to find.
- Never read or search more just to have something to save.
- System summaries name the key functions and what each does, not just the files.

These rules are now in the hook's command list, which is the text Claude actually sees each session.
