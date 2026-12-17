# Systems

A system is a feature area of a project, such as the match system, the inventory or the save system. Token Saver stores, for each system:

- its name,
- a summary of how it works that names the key functions and what each does,
- the files that implement it,
- optionally, facts and gotchas about it, and links to other systems.

## Why

When a user asks about the match system, Claude normally lists folders and searches the code to find it. With systems stored, Claude runs one lookup and gets the files and a summary straight away, then reads only those files.

## How it works

1. Claude saves a system after it has worked out where a feature lives:

       token-saver system store "store_transact in server/wftfserver.nvgt handles buy and sell (negative amount sells); the purchase message handler asks for the amount." server/wftfserver.nvgt server/includes/store.nvgt

2. The session start overview lists the names of all known systems, so Claude knows they exist.
3. Claude looks one up by name or by words from the user's request:

       token-saver find match system

   The answer shows the summary, the files, and any facts recorded about that system. Matching uses the system's name, summary and file paths, and skips filler words like "how", "where", "does" and "system". When no system matches a word exactly, words of five letters or more are matched on their first five letters, so "bundler" finds a system whose file is bundling.cpp.

   For each function the summary names, the answer gives the line where it starts now, read from the files at lookup time. It also lists up to five other functions defined in the system's files whose names share words with the search, best match first, because a summary cannot name every function. Words that already appear in the system's name, summary or files only picked the system, so the functions are matched on the other words, needing two of them when there are two or more. When every word is already in the system, no extra functions are listed. A search for "bundler copy libraries" finds copy_shared_libraries even when the summary only names the bundler's main steps. Word matching compares the first five letters, so "bundler" matches "bundle". C++ methods defined outside their class, such as pack::open, are found too.

## Staleness for systems

A system's files are edited all the time, so an edit does not mark them stale. A file is only flagged, as MISSING, when it no longer exists. The summary carries the date it was last updated, and Claude should update it when it notices the system has changed in a big way.

## Storage

A system is an entity of kind "system", with the summary in the entity's summary column. Each file is a location fact on that entity, keyed by its path. No schema change was needed.

## Lessons from live run 4

Claude's own search finds files in one or two calls, even in a large project, so a system that only lists files saves little. A system pays off when its summary names the key functions and what they do, so a later session can go straight to the right function and read less. Systems must also be saved from what Claude already learned for the task: in run 4, saving a system made Claude read extra code, and that one session cost more than the savings elsewhere. The hook's guidance now says both things.
