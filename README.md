# Loop Engineering

A collection of loop-based engineering projects and demos.

## Projects

### Watch Loop

A single-file demo that simulates a long-running background task.

- `long_task.py` - Sleeps for 30 seconds, then writes `task_complete.txt`
- Run `python long_task.py` in the background
- Poll every 10 seconds for `task_complete.txt`
- Reports completion exactly once, then stops

## Getting Started

```bash
cd Projects/watch-loop
python long_task.py
```

## Notes

- `task_complete.txt` is written to the current working directory
- The task takes ~30 seconds to complete
- First check will always miss it; expect ~3 checks before completion
