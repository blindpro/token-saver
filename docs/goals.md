# Goals and how we measure them

## Goals

1. Cut the tokens Claude spends on orientation at the start of a session in a project it has seen before.
2. Give accurate answers. A wrong cached fact (for example an old build command) costs more than no fact, because Claude acts on it, fails, and then has to investigate anyway.
3. Stay small. The MCP tool definitions themselves are sent to Claude on every request, so every tool and every word in its description has a cost. Aim for about 6 tools.
4. Be local and private. Nothing leaves the machine.
5. Work for any language or project type.

## Non-goals, at least for version 1

- Indexing every function and class in the code. Claude's own search tools (Grep, Glob) are already good at that, and a code index goes stale quickly. We store knowledge about the project, not a copy of the code.
- Semantic or vector search. Plain text search in SQLite is enough to start.
- Sharing knowledge between team members. Possible later.

## What counts as a "fact"

Things that are true about the project, change rarely, and are expensive to rediscover. Examples:

- "Primary language: TypeScript."
- "Build command: npm run build."
- "Tests: pytest, run from the repo root, needs the DATABASE_URL environment variable."
- "Deploy: pushing to main triggers the GitHub Actions workflow deploy.yml, which deploys to Fly.io."
- "Gotcha: the dev server must be restarted after editing config/routes.ts."
- "The payments module talks to Stripe through src/billing/client.ts."

## How we will measure savings

Without measurement we will not know if this works, so this is part of the plan, not an afterthought.

1. Pick 3 to 5 real projects of different kinds (a Python app, a Node app, something with Docker, and so on).
2. For each, write a few standard starting prompts, such as "run the tests and fix the first failure" or "how is this deployed?".
3. Run each prompt in a fresh session twice: once without Token Saver and once with it, after the database has been filled.
4. Record total input and output tokens for each run. Claude Code shows usage with the /cost command, and session logs can be read afterwards.
5. Also record whether the task succeeded, so we notice if savings come with wrong answers.

### Running it live

The plan is to run these as real sessions, driven automatically, using small example game projects (for example a Python game with pygame and a browser game in JavaScript), since they have build, run and test steps worth discovering.

1. Each session is started with Claude Code in non-interactive mode: claude -p with the prompt, and the option --output-format json. That output includes the token usage and cost of the session, so nothing has to be read off the screen.
2. Each game project gets a series of separate sessions, one after another, so later sessions can benefit from what earlier ones recorded. For example: session 1 "how do I run this game?", session 2 "add a pause key", session 3 "run the tests and fix any failure".
3. The same series runs twice on identical copies of the project: once with Token Saver registered and once without. The MCP server is turned on or off per run with the --mcp-config option, so the two runs differ only in that.
4. A small script under a tests/live folder drives the runs and writes a summary: tokens per session, total per series, and whether each task succeeded.

Success for version 1: a clear reduction in tokens on the orientation-heavy prompts, with no drop in success rate. We should also check the overhead in sessions where Token Saver is not used at all, since the tool definitions cost something on every request.
