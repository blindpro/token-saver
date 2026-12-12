# The skill

## Do we need one?

Probably yes, but a small one. The MCP tool descriptions say what each tool does. They do not say when to use them, or that Claude should check the database before exploring files, or that it should save what it learns. Without that guidance Claude tends to explore the way it always does and the database goes unused.

There are three places such guidance can live, and they cost different amounts:

1. MCP server instructions: the server can send a short instruction text when it connects. Always loaded, so keep it to two or three sentences.
2. A skill: only a one-line description is always loaded. The full text is read only when relevant, so it can be longer and more detailed. This is the main home for the guidance.
3. A line in the project's CLAUDE.md: always loaded, but per project. Useful as a nudge, not required.

Plan: a two-sentence server instruction, plus the skill below.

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

    Keep each value to one short sentence. Pass source_file when the fact
    came from a file. After a stored command works, call verify_fact with
    confirmed.

## Things to test with the skill

- Does Claude actually call get_overview first, or does it still list files?
- Does it record too much, filling the database with noise? If so, tighten the "recording" rules.
- Does it record too little? If so, add examples.
- Does the skill description trigger in the right situations?
