# AGENTS.md

## Repo Structure

Simple multi-project demo repo. Each project lives in `Projects/<name>/` and is self-contained. No monorepo tooling, no shared dependencies.

- `Projects/watch-loop/` — Python demo with its own `AGENTS.md`. **Read that file before working here.**
- `Projects/2-test-pass/` — Empty placeholder; no code yet.

## No Build / Test / Lint Infrastructure

There is no linting, testing, typechecking, CI, or formatter configured anywhere. Do not attempt to run `pytest`, `npm test`, `ruff`, `mypy`, or similar — none are set up.

## Conventions

- Python is the only language in use.
- Keep each project self-contained in its own `Projects/<name>/` directory.
- Prefer background execution for long-running tasks (the watch-loop pattern).
