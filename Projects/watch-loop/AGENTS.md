# AGENTS.md

## Project

Single-file demo: `long_task.py` sleeps 30 seconds then writes `task_complete.txt`.

## Watch Loop Task

Run `python long_task.py` in the background, then poll every 10 seconds for `task_complete.txt`. Report completion exactly once, then stop. Never modify `long_task.py`.

## Gotchas

- `task_complete.txt` is written to the current working directory (wherever `python` is invoked).
- The task takes ~30 seconds. First check will always miss it; expect ~3 checks before completion.
