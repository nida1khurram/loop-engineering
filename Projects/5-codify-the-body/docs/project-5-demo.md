# Project 5 — Demonstration Guide

This guide explains exactly how to reproduce the dynamic fix workflow demo.

## Run command

From the project directory, run ONE command (nothing else):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run-fix-workflow.ps1
```

On Unix / bash:

```bash
bash scripts/run-fix-workflow.sh
```

No per-candidate commands, no manual reviewer invocation, no step-by-step
prompting.

## What happens

1. **Candidates are loaded** from `candidates.json` (candidate-1, candidate-2,
   candidate-3).
2. **Baseline is captured** — the 8 pre-existing failing tests are recorded in
   `results/baseline_failures.txt`.
3. **Worktrees are created** — one isolated git worktree per candidate, each on
   its own branch:
   - `fix/candidate-1-tax` -> `.worktrees/candidate-1/`
   - `fix/candidate-2-bad` -> `.worktrees/candidate-2/`
   - `fix/candidate-3-shipping` -> `.worktrees/candidate-3/`
4. **Implementations start in parallel** — three implementer processes are
   launched simultaneously (`System.Diagnostics.Process` on Windows /
   `&`+`wait` on Unix), each working only inside its own worktree.
5. **Implementation processes finish** — the orchestrator waits for every
   implementer before continuing.
6. **Reviewers run** — each candidate's worktree is reviewed independently
   (scoped verification + full suite + diff/scope/weakening checks).
7. **Reviewer exit codes are captured** — exit code 0 = PASS, non-zero = FAIL.
8. **PASS/FAIL results are generated** per candidate in `results/`.
9. **Final summary is printed**:

```
========================================
  FIX WORKFLOW RESULT
========================================
  candidate-1     PASS
  candidate-2     FAIL
  candidate-3     PASS
========================================
  TOTAL
========================================
  PASS: 2
  FAIL: 1
========================================
```

## Run twice

Run the SAME command a second time. The orchestrator cleans its own previous
worktrees/branches and repeats everything from scratch.

**RUN #1** (actual observed result):

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS
PASS: 2 FAIL: 1
```

**RUN #2** (actual observed result):

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS
PASS: 2 FAIL: 1
```

## Fresh session

Open a brand-new shell (`cmd.exe` -> `powershell -NoProfile`) and run the same
one command. Because the workflow keeps no in-memory or conversational state,
the fresh session behaves as a fresh execution:

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS
PASS: 2 FAIL: 1
```

Observation (documented in README): **Fresh session has no previous
conversational state.** Every run is self-sufficient — state lives in the
repository (candidates.json, baseline capture, worktree contents, result
files), not in any agent's memory.

## Inspecting the evidence

After a run:

- `results/summary.json` — machine-readable verdicts and counts.
- `results/<id>_reviewer.json` — decision, reasons, test command/result,
  worktree, branch.
- `results/<id>_review_output.txt` — full reviewer transcript.
- `results/<id>_implementer.json` — what the implementer changed and the diff.
- `results/baseline_failures.txt` — the pre-existing failing tests.

Worktrees and branches (`fix/candidate-*`) are left available for inspection;
see cleanup below.

## Cleanup (safe)

To remove the generated evidence and candidate branches after inspecting:

```powershell
# from the project directory
git worktree remove --force .worktrees\candidate-1
git worktree remove --force .worktrees\candidate-2
git worktree remove --force .worktrees\candidate-3
git worktree prune
git branch -D fix/candidate-1-tax fix/candidate-2-bad fix/candidate-3-shipping
Remove-Item -Recurse -Force .worktrees, results
```

The main working tree and your changes are never touched by the workflow or
this cleanup.

## Engine vs Loop

```
ENGINE = one execution
         (load + worktrees + parallel implementers + reviewers +
          exit-code verdicts + summary, then STOP)

LOOP   = execution + heartbeat + persistent state
```

This demo is an **engine**. It becomes a loop when you add:

1. **HEARTBEAT** — a trigger (cron/timer/event) that runs the workflow again.
2. **PROGRESS FILE** — persisted state (e.g. `progress.json`) so future runs
   know what happened previously.