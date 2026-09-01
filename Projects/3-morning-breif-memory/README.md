# Morning Brief — Spine Loop

A dependency-free, cron-safe Python script that scans this repo for `# TODO:` comments, remembers what it has already reported in `progress.md`, and logs only newly-found TODOs with a timestamp.

## What this project demonstrates

This project demonstrates two ideas:

1. **Unattended schedule** — the script (`run.py`) is designed to be run over and over, either manually or automatically (e.g. via cron). It requires no input, makes no external network calls, and never gets "stuck" waiting for anything, so it can be left to run on a schedule unattended.

2. **The spine (memory across runs)** — most naive scripts that scan for TODOs would simply list everything every time it runs. This script instead keeps a "memory" file (`progress.md`) that records what has already been reported in past runs. On each run it reads that memory, gathers the current TODO comments, diffs the two, and **only reports what is new**. Old entries are never deleted and never duplicated. The memory file grows over time like a spine of past runs — hence the name.

## How it works

The logic follows the spine-loop pattern from `.opencode/skills/spine-loop-runner/SKILL.md`:

1. **Read memory** — `run.py` parses `progress.md` from top to bottom and builds a set of unique identifiers for every TODO already logged.
2. **Gather fresh data** — it scans all `*.py` files in the repo for `# TODO:` comments using a regex.
3. **Diff against memory** — each gathered TODO produces a unique identifier (`filepath:line:text`). Only TODOs whose identifier is not in the already-seen set are considered "new".
4. **Summarize** — the new items are formatted into a short human-readable list.
5. **Append** — the formatted, dated entry is appended to `progress.md`. Nothing is ever truncated or overwritten.

## File structure

- `run.py` — the main script. Runnable manually or via cron. Gathers TODOs, diffs against memory, and appends new findings.
- `progress.md` — the memory file. Records every run's findings with a timestamp. Initialized with a header and an empty log section.
- `sample_todo.py` — a small dummy file containing 5 real `# TODO:` comments so there is something for the first run to gather.
- `.opencode/skills/spine-loop-runner/SKILL.md` — the project-local skill that documents the spine-loop pattern this project follows.
- `schedule.txt` — a documented example cron line (commented out) for scheduling.

## Requirements

- Python 3 (any reasonably modern version, e.g. 3.8+).
- No external dependencies — the script uses only the Python standard library (`argparse`, `os`, `re`, `datetime`, `sys`, `glob`).

## How to run manually

From the project directory:

```bash
python3 run.py
```

This gathers TODOs, diffs against `progress.md`, and appends any new findings with a timestamp.

To preview what would be logged without writing anything:

```bash
python3 run.py --dry-run
```

The `--dry-run` flag prints the would-be entry to the terminal and leaves `progress.md` untouched — useful for testing or checking before committing a real run.

## How to schedule it

The project includes a commented cruft example in `schedule.txt`; the actual cron line is:

```
# crontab -e
0 9 * * * cd /path/to/this/folder && python3 run.py >> run.log 2>&1
```

Breaking it down:

- `0 9 * * *` — cron schedule: run at 09:00 every day.
- `cd /path/to/this/folder` — change into the project directory so `run.py` finds the right `progress.md`.
- `python3 run.py` — run the script.
- `>> run.log 2>&1` — append all output (stdout and stderr) to `run.log` so you have a record of each scheduled run.

Replace `/path/to/this/folder` with the absolute path to the project. To install, run `crontab -e` and add the line. (On Windows, use Task Scheduler instead of cron.)

## progress.md format

Each run appends a dated section like this:

```md
## Run: 2026-09-01 14:32
Found 2 new TODOs:
  - sample_todo.py:12 — TODO: handle empty input
  - sample_todo.py:20 — TODO: add retry logic

---
```

If a run finds nothing new, it still logs an entry proving it actually ran:

```md
## Run: 2026-09-01 14:33
No new items found

---
```

**Why identifiers are used:** to avoid duplication, each TODO is keyed by a unique identifier — `filepath : line_number : comment_text`. On every run, `run.py` parses the whole of `progress.md` to rebuild the set of already-seen identifiers *before* comparing. Because the identifier embeds the line number and text, two different TODOs (or the same TODO that later moved to a different line) are treated correctly. This is what makes repeated runs idempotent-safe.

## How to verify it's working (the "done" test)

The definitive test proves the memory ("spine") works across runs:

1. **Run once** — from the project directory run `python3 run.py`. It should log all 5 TODOs from `sample_todo.py`.
2. **Run again immediately** — `python3 run.py`. It should log `No new items found`, because nothing changed and the TODOs are already in memory.
3. **Add one new TODO** — edit `sample_todo.py` and add a single new `# TODO:` comment.
4. **Run a third time** — `python3 run.py`. It should log **only** the one new TODO, not re-log the previous five.

If step 4 reports exactly one new item, the spine works: the script built on run 1's memory rather than starting from scratch. Open `progress.md` to confirm the three dated sections are appended in order with no duplicates.

## Design decisions / trade-offs

- **TODO comments vs. commit-log gathering.** Todo-comment gathering was chosen as the default because it has no dependency on git history — it reads plain files and works in any directory, even one without a git repository. Commit-based gathering would be more "real-world" for tracking work done, but requires git and adds history-handling complexity. The skill and code leave room to add a commit-based method later.
- **Identifier / dedup strategy.** Using `filepath:line:text` as the unique key is simple and reliable: it ties each logged item back to both its location and its content, so the same TODO at the same place isn't reported twice. A minor trade-off is that if a TODO's text or line changes, it counts as "new" again — acceptable for a small demo, and avoids comparing fuzzy text.
- **Append-only memory.** `progress.md` is only ever appended to, never truncated. This preserves the full history of runs (the "spine") at the cost of a slowly growing file — fine for a scheduled task.

## Possible extensions

- **Switch to commit-based gathering** — replace the TODO scanner with a `git log` / `git diff` step to report new commits instead of (or in addition to) TODOs.
- **Email the summary** — send the entry to a mailbox after each run (stdlib `smtplib`, or a small third-party helper if the user allows dependencies).
- **Post to Slack** — use Slack's webhook API to send each new finding to a channel.
- **Add filtering** — e.g. ignore TODOs matching certain patterns, or only report by file/directory.
- **Add deduplication by normalized text** — instead of exact line+text matching, normalize content to catch reworded TODOs.

## Built with the spine-loop-runner skill

This project was built following the `.opencode/skills/spine-loop-runner/` skill in this repo. That skill documents the "spine-loop" pattern in detail: read the memory file → gather fresh data → diff against what's already logged → summarize only what's new → append with a timestamp → never delete or duplicate old entries. It also defines the run-entry format, the `--dry-run` flag, and the two-run verification test, all of which are implemented here. If you extend this project (e.g. adding a new gathering method), consult that skill first.

---

## Project Prompt

This is a TWO-PHASE task. Complete PHASE 1 fully before starting PHASE 2.

### PHASE 1: Create the skill first

Create a project-local OpenCode skill BEFORE writing any project code.

1. Create the directory: `.opencode/skills/spine-loop-runner/`
2. Inside it, create a file `SKILL.md` that starts with YAML frontmatter:
   ```
   ---
   name: spine-loop-runner
   description: Use this skill whenever building, running, or extending a scheduled task that has memory across runs (a "spine") — specifically the spine-loop project in this repo, which reads progress.md, gathers TODO comments (or git commits), diffs against what's already logged, and appends only new findings with a timestamp. Also use it when asked to verify no duplicate entries appear across runs, or to add a new gathering method.
   license: MIT
   ---
   ```
3. Below the frontmatter, write clear instructions covering:
   - The core pattern: read memory file -> gather fresh data -> diff against memory -> summarize only what's new -> append with timestamp -> never delete/duplicate old entries
   - How to implement the "already seen" tracking: parse progress.md on every run to build a set of unique identifiers (file:line:text for TODOs, or commit hash for commits) before comparing
   - How run.py should support a `--dry-run` flag that prints without writing
   - How to structure a dated run entry in progress.md (e.g. `## Run: YYYY-MM-DD HH:MM` followed by a bulleted list or "No new items found")
   - How to verify correctness: run once, add one new item, run again, confirm only the new item appears — this is the proof the memory/spine works
   - Reminder to keep the implementation dependency-free (Python stdlib only) unless the user explicitly asks otherwise

### PHASE 2: Build the project using that skill

Now use the spine-loop-runner skill you just created to build the actual project, directly in the CURRENT working directory (do NOT create a spine-loop/ subfolder — this folder IS the project).

**Goal:** Create a script that can be run repeatedly (simulating a scheduled/cron job) which:
1. Reads a `progress.md` file to see what has already been recorded in past runs.
2. Gathers something simple and real from this repo — all TODO comments currently in the codebase.
3. Compares what it just gathered against what's already in `progress.md`, and identifies only the NEW items.
4. Writes a short, human-readable summary of only the new findings.
5. Appends that summary to `progress.md` along with the current date/timestamp, without deleting or duplicating previous entries.

**Files to create (directly in current folder):**
- `run.py` — the main script, runnable manually and safe to schedule via cron
- `progress.md` — the memory file, initialized with a simple header and empty log section
- `sample_todo.py` — a small dummy file containing 3-4 `# TODO:` comments so there's something real to gather on first run
- `README.md` — full project documentation

**Core logic details:**
- Idempotent-safe: running twice back to back must NOT re-log the same TODOs a second time.
- Track "already seen" items via a unique identifier stored in progress.md (file path + line number + comment text). Parse progress.md on each run to build the set of already-seen identifiers before comparing.
- Each run appends a new dated section to progress.md.
- If a run finds nothing new, still log an entry saying "No new items found" with the date, proving the loop actually executed and checked.
- Add an optional `--dry-run` flag that prints what it would log without writing to progress.md.

**Testing / proof of "spine" working:**
1. Run the script once (`python3 run.py`) and show the resulting `progress.md`.
2. Add ONE new TODO to `sample_todo.py` (simulating new work happening).
3. Run the script a second time and show that `progress.md` now only logs the ONE new TODO, not the ones already recorded in run 1.
4. Explicitly point out that run 2 built on run 1's memory instead of starting from scratch — this is the proof the spine/memory works.
