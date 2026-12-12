# Keeping facts fresh

A cache that is quietly wrong is worse than no cache. This is the hardest part of the project and the part that makes it trustworthy.

## The approach: fingerprints

1. When a fact comes from a file, we store that file's path and a fingerprint of its contents (a SHA-256 hash). Any change to the file, even one character, gives a different fingerprint.
2. When a fact is read, the server re-computes the fingerprint of its source file. Hashing a small config file takes well under a millisecond.
3. If the fingerprint differs, or the file is gone, the fact is returned with the label "possibly stale".
4. The scanner, when it re-runs, refreshes its own facts automatically. Facts from Claude or the user stay flagged until Claude or the user confirms or corrects them.

## Facts with no source file

Some facts come from experience, not a file. For example: "the tests are flaky when run in parallel". These have no fingerprint, so instead:

- They carry a verified_at date. Answers show their age, such as "verified 40 days ago", so Claude can judge.
- Optionally, after a set number of days without being verified, their confidence is lowered.

## Learning from outcomes

The strongest signal is actually running something. When Claude runs a stored build or test command:

- If it works, Claude calls verify_fact with confirmed. Confidence goes up and the date is refreshed.
- If it fails because the command is wrong, Claude corrects it.

A later version could do this automatically with a Claude Code hook that watches commands as they run, with no extra tokens at all.

## Conflicts

If two facts disagree, for example the scanner says npm but Claude recorded pnpm, both are kept, and the answer shows both with their sources. The user's word wins over Claude's, and Claude's verified facts win over the scanner's guesses.
