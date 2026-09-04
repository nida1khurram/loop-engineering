# Loop Engineering

A collection of loop-based engineering projects and demos.

## Projects

### Watch Loop

A single-file demo that simulates a long-running background task.

- `long_task.py` - Sleeps for 30 seconds, then writes `task_complete.txt`
- Run `python long_task.py` in the background
- Poll every 10 seconds for `task_complete.txt`
- Reports completion exactly once, then stops

### Project 5 — Dynamic Fix Workflow

A parallel draft-and-review engine in `Projects/5-codify-the-body/`. One
command runs several bug-fix candidates in isolated git worktrees,
implements them in parallel, reviews each independently, and reports per
candidate PASS/FAIL from reviewer exit codes. Reuses the Project 4 fix loop
body. See `Projects/5-codify-the-body/README.md` and
`Projects/5-codify-the-body/docs/project-5-demo.md`.

## Getting Started

```bash
cd Projects/watch-loop
python long_task.py
```

## Notes

- `task_complete.txt` is written to the current working directory
- The task takes ~30 seconds to complete
- First check will always miss it; expect ~3 checks before completion
