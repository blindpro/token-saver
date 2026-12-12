# Systems

A system is a feature area of a project, such as the match system, the inventory or the save system. Token Saver stores, for each system:

- its name,
- a summary of how it works, in one or two sentences,
- the files that implement it,
- optionally, facts and gotchas about it, and links to other systems.

## Why

When a user asks about the match system, Claude normally lists folders and searches the code to find it. With systems stored, Claude runs one lookup and gets the files and a summary straight away, then reads only those files.

## How it works

1. Claude saves a system after it has worked out where a feature lives:

       token-saver system match "Pairs players by rating; the queue is polled every 2 seconds." src/match.js src/match/queue.js

2. The session start overview lists the names of all known systems, so Claude knows they exist.
3. Claude looks one up by name or by words from the user's request:

       token-saver find match system

   The answer shows the summary, the files, and any facts recorded about that system. Matching uses the system's name and summary, and skips filler words like "how", "does" and "system".

## Staleness for systems

A system's files are edited all the time, so an edit does not mark them stale. A file is only flagged, as MISSING, when it no longer exists. The summary carries the date it was last updated, and Claude should update it when it notices the system has changed in a big way.

## Storage

A system is an entity of kind "system", with the summary in the entity's summary column. Each file is a location fact on that entity, keyed by its path. No schema change was needed.
