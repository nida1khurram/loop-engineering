---
name: spine-loop-runner
description: Use this skill whenever building, running, or extending a scheduled task that has memory across runs (a "spine") — specifically the spine-loop project in this repo, which reads progress.md, gathers TODO comments (or git commits), diffs against what's already logged, and appends only new findings with a timestamp. Also use it when asked to verify no duplicate entries appear across runs, or to add a new gathering method.
license: MIT
---

# Spine-Loop Runner Skill

## Overview

A "spine-loop" is a scheduled task that remembers what it has already done. Each run reads a memory file, gathers fresh data, diffs against what's stored, logs only new findings, and appends them. The memory file **grows** over time; nothing is ever deleted or duplicated.

## Core Pattern

1. **Read memory file** (`progress.md`) — parse every previous run entry to build a set of "already seen" identifiers.
2. **Gather fresh data** — scan the repo for TODO comments (or git commits, or any other source of items).
3. **Diff** — compare gathered items against the already-seen set. Only items NOT in the set are "new."
4. **Summarize** — produce a short human-readable list of the new items.
5. **Append** — write a new dated section to `progress.md` with the summary (or "No new items found").
6. **Never delete or duplicate** — old entries stay untouched; the new section is appended at the end.

## "Already Seen" Tracking

On every run, parse `progress.md` from top to bottom. Each logged item has a unique identifier:

- For TODO comments: `filepath:line_number — comment_text`
- For git commits: the full commit hash

Build a `set()` of these identifiers in Python. When comparing, only items whose identifier is NOT in the set are considered new.

## Run Entry Format in progress.md

```
## Run: YYYY-MM-DD HH:MM
Found N new items:
- filepath:line — TODO: description
- filepath:line — TODO: description

---
```

If nothing new:

```
## Run: YYYY-MM-DD HH:MM
No new items found.

---
```

## The `--dry-run` Flag

`run.py` must accept `--dry-run` as a CLI argument. When set:
- The script gathers and diffs as normal.
- It prints the summary to stdout.
- It does **not** write to `progress.md`.

Implementation: use `argparse` with `parser.add_argument("--dry-run", action="store_true")`.

## Verification Test (Proving the Spine Works)

1. Run `python3 run.py` — should log all TODOs (first run, nothing seen before).
2. Run `python3 run.py` again immediately — should log "No new items found" (idempotent).
3. Add one new TODO to any file.
4. Run `python3 run.py` — should log ONLY the new TODO, not the ones from step 1.

This four-step test is the definitive proof the memory/spine works.

## Dependencies

Keep the implementation **dependency-free** (Python stdlib only) unless the user explicitly asks otherwise. Use `argparse`, `os`, `re`, `datetime`, and `glob` as needed.

## Code Style

- Clean, minimal, well-commented code.
- Each function should do one thing.
- `progress.md` must never be truncated or overwritten — only appended to.
