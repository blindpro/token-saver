# Data model

This document explains the database from the ground up, since databases are new territory.

## A quick primer

- SQLite is a database that lives in a single file. There is no server to run. Python can read and write it with the built-in sqlite3 module.
- A table is like a spreadsheet: it has named columns, and each row is one record.
- A primary key is a column that uniquely identifies each row, usually a number named id that SQLite fills in automatically.
- A foreign key is a column that points at the id of a row in another table. That is how tables link together.
- An index makes searching a column fast, like the index at the back of a book.
- SQL is the language used to ask questions, for example: select every fact whose category is build.

## Why SQLite and not a "real" graph database

A knowledge graph is just two things: nodes (things) and edges (relationships between things). Both fit naturally into two SQLite tables. Graph databases such as Neo4j need a separate server, more setup and more to learn, and our graph will hold hundreds of items, not millions. SQLite is more than enough and can be swapped later if ever needed.

## The core idea: entities, facts and links

- An entity is a thing in the project: the project itself, a module, a service, a command, a config file, an external system like a database or cloud provider.
- A fact is a short statement about an entity: "the build command is npm run build".
- A link is a relationship between two entities: "the api service depends on the postgres database".

## Tables

### entities

One row per thing.

- id: number, primary key.
- kind: what type of thing it is. One of project, module, service, command, file, external, environment.
- name: a short name, such as "api", "postgres" or "src/billing".
- summary: one or two sentences describing it.
- created_at and updated_at: timestamps.

Names are unique on their own, so Claude can refer to an entity just by its name, such as "api", without also having to remember its kind. The project itself is always the entity named "project".

### facts

One row per statement. This is the most important table.

- id: number, primary key.
- entity_id: foreign key to entities. Which thing the fact is about.
- category: one of overview, language, build, test, run, deploy, dependency, convention, gotcha, location.
- key: a short label, such as "command", "framework" or "entry_point".
- value: the fact itself, in plain text, kept short.
- source: where the fact came from. Either scanner, claude or user.
- confidence: a number from 0 to 1. Scanner facts from a config file are high. A guess Claude made is lower. Facts the user confirmed are 1.
- source_file: the file the fact was learned from, if any, such as package.json.
- source_hash: a fingerprint (a SHA-256 hash) of that file's contents at the time. If the file changes, the fingerprint changes, and we know the fact might be stale. See staleness.md.
- verified_at: when the fact was last confirmed to be true, for example after a build command actually succeeded.
- created_at and updated_at.

For most categories, each source keeps one value per entity and key. Recording "build command" again from the same source updates that fact instead of creating a duplicate. The scanner, Claude and the user each have their own row, so the scanner never overwrites what Claude or the user said. When they disagree, both are returned, the user's first, then Claude's, then the scanner's. Gotchas and conventions are lists instead: every distinct statement gets its own row, and repeating one (ignoring capital letters) does not add a duplicate.

### links

One row per relationship between two entities.

- id: number, primary key.
- from_entity_id and to_entity_id: foreign keys to entities.
- relation: a verb such as depends_on, deploys_to, configured_by, part_of, calls.
- note: optional short explanation.

### file_hashes

Remembers the fingerprint of each important file at the last scan, so the server can quickly tell what changed since then.

- path: the file path relative to the project root, primary key.
- hash: the SHA-256 of the contents.
- scanned_at: timestamp.

### facts_search

A full text search table (SQLite's FTS5 feature) that mirrors the category, key and value columns of facts. It lets Claude search with plain words, like "docker" or "migration", and get the matching facts ranked by relevance. It is kept in sync with triggers, which are small rules SQLite runs automatically whenever a fact is added, changed or removed.

### meta

Key and value pairs for the database itself, such as the schema version. The schema version lets later versions of Token Saver upgrade old databases safely.

## Example contents

For a small Node web app, the database might hold:

- Entity "project: my-shop", with facts: language TypeScript, framework Next.js, package manager pnpm.
- Entity "command: build", with fact: value "pnpm build", source scanner, source_file package.json.
- Entity "command: test", with facts: "pnpm test" from the scanner, and a gotcha from Claude, "needs Docker running for the integration tests".
- Entity "external: postgres", linked to the project with depends_on.
- Entity "external: vercel", linked to the project with deploys_to, fact from ci.yml.

## The real SQL

The schema lives in the file src/token_saver/db.py, in the list named MIGRATIONS. Each entry upgrades the database by one version, and the meta table records which version a database is at, so old databases are upgraded automatically when a newer Token Saver opens them. Never edit a migration that has shipped: add a new one.
