# Project 5 — Dynamic Fix Workflow

A **parallel draft-and-review engine**. One command loads several bug-fix
candidates, gives each an isolated git worktree, runs each implementer **in
parallel**, then independently reviews every candidate and produces an
individual PASS/FAIL verdict from the reviewer's exit code.

This project **codifies the body of Project 4** (the fix skill, the
implementer/maker, the reviewer/checker, the worktree isolation, and the
PASS/FAIL behavior) into one reusable OpenCode shell workflow that processes
several candidates from a machine-readable manifest.

## 1. Project Objective

Build ONE command/script that executes the entire draft-and-review workflow
without step-by-step prompting:

```
ONE COMMAND
    |
    v
Load candidate issues
    |
+---+---+---+
|   |   |   |
v   v   v
#1  #2  #3          <- candidates
|   |   |
v   v   v
WT1 WT2 WT3         <- isolated worktrees/branches
|   |   |
v   v   v
I1  I2  I3          <- implementers run IN PARALLEL (& / wait)
|   |   |
+---+---+---+
    |
   wait
    |
+---+---+---+
|   |   |   |
v   v   v
R1  R2  R3          <- reviewers (each inspects its own worktree)
|   |   |
v   v   v
PASS FAIL PASS      <- exit-code verdicts
```

Every candidate receives its own verdict. One failing candidate never blocks
the others.

## 2. Relation to Project 4

Project 4 built a single **"fix loop with a real checker"**: one task, one
implementer, one reviewer, PASS/FAIL, a deliberately bad fix, and a human
gate. Project 5 reuses that body and multiplies it over several candidates
run in parallel:

| Project 4 artifact            | Reused as Project 5 equivalent                       |
|-------------------------------|-----------------------------------------------------|
| `.skills/fix-bug/SKILL.md`    | `.skills/fix-bug/SKILL.md` (same skill)             |
| `scripts/implement.py`        | `scripts/implement_candidate.py` (per candidate)     |
| `scripts/review.py`           | `scripts/review_candidate.py` (per candidate)        |
| `git worktree` isolation      | `.worktrees/<candidate>/` worktrees                  |
| PASS/FAIL verdict logic       | Reviewer exit code 0 = PASS, non-zero = FAIL        |
| Deliberately bad fix scenario | `candidate-2` (weakened assertion)                  |

## 3. The Three Candidates

`candidates.json` defines the candidates. Each has a unique ID, description,
expected/current behavior, branch, worktree, verification command, and the
exact fix to apply.

| ID           | Description                                                    | Fix type | Expected verdict |
|--------------|----------------------------------------------------------------|----------|------------------|
| candidate-1  | `calculate_tax` returns `price + tax_rate` instead of `price + price * tax_rate` | good | PASS  |
| candidate-2  | Deliberate bad fix: weakens the test to accept the buggy output | bad  | FAIL  |
| candidate-3  | `calculate_shipping` returns `weight / rate_per_kg` instead of `weight * rate_per_kg` | good | PASS |

Sample manifest entry:

```json
{
  "id": "candidate-1",
  "description": "Fix calculate_tax: price + tax_rate should be price + price * tax_rate",
  "expected_behavior": "calculate_tax(100, 0.2) returns 120.0",
  "current_behavior": "calculate_tax(100, 0.2) returns 100.2",
  "branch": "fix/candidate-1-tax",
  "worktree": ".worktrees/candidate-1",
  "verification": "python -m pytest tests/test_calculator.py::TestCalculateTax -v",
  "fix_type": "good",
  "apply_fix": {
    "file": "app/calculator.py",
    "old": "return price + tax_rate",
    "new": "return price + price * tax_rate"
  }
}
```

## 4. Candidate Manifest

`candidates.json` is the machine-readable list the workflow iterates over.
The orchestrator does **not** hard-code a separate workflow per candidate; it
loads the manifest and drives every candidate through the same pipeline.

## 5. Fix Skill

`.skills/fix-bug/SKILL.md` — the reusable bug-fixing skill inherited from
Project 4: understand the bug, reproduce the failure, locate the root cause,
make the smallest safe change, add/update a regression test, run the suite,
review the diff, report. It is referenced by documentation but the automated
runner mechanically applies the candidate's `apply_fix` entry from the
manifest.

## 6. Worktree Isolation

Before implementation, the orchestrator creates, for every candidate, a
dedicated git worktree from `HEAD` and a dedicated branch:

```
fix/candidate-1-tax      ->  .worktrees/candidate-1/
fix/candidate-2-bad      ->  .worktrees/candidate-2/
fix/candidate-3-shipping ->  .worktrees/candidate-3/
```

Because each candidate is on its own worktree and branch, the simultaneous
implementers cannot collide. The main working tree is never checked out,
modified, or reset by candidate work.

## 7. Parallel Fan-Out

The implementation phase runs **in parallel**, not sequentially. Identical
verdicts hold even though the implementers race each other.

- Windows / PowerShell (`run-fix-workflow.ps1`): the three implementers are
  launched as background OS processes (`System.Diagnostics.Process`), then the
  orchestrator `WaitForExit()`s each one — the PowerShell equivalent of `&`
  and `wait`.
- Unix / bash (`run-fix-workflow.sh`): the three implementers are launched
  with `&` and joined with `wait`.

No candidate is forced to wait for another before starting.

## 8. Implementer

`scripts/implement_candidate.py <id> <project_root>` runs inside the
candidate's worktree:

1. Reproduces the bug (runs the suite, counts failures).
2. Applies the candidate's `apply_fix` edit from the manifest.
3. Re-runs the suite.
4. Captures the git diff.
5. Stages the change and writes `results/<id>_implementer.json`.

It works only inside its assigned worktree and never modifies the main
working tree.

## 9. Reviewer

`scripts/review_candidate.py <id> <project_root> [baseline]` independently
inspects the candidate's **actual worktree** — it does not trust the
implementer's report. It:

1. Runs the candidate's scoped verification command.
2. Runs the full suite independently.
3. Compares failures against the pre-existing **baseline** captured before any
   candidate ran (other candidates' bugs in the baseline are not blamed on
   this candidate).
4. Checks the requirement/fix is actually present.
5. Checks scope (no unrelated files changed).
6. Checks for weakened assertions / hacks (rejects `candidate-2`).

The reviewer writes `results/<id>_reviewer.json` and exits with a signal.

## 10. Exit-Code Checker

The reviewer's **exit code** is the machine-readable verdict:

```
EXIT CODE 0        ->  PASS
NON-ZERO EXIT CODE ->  FAIL
```

The orchestrator only looks at the exit code — human-readable output is
captured for explanation, never parsed for the verdict.

## 11. Result Files

`results/` is produced for every run and makes the workflow observable:

```
results/
├── baseline_failures.txt           # pre-existing failing tests (baseline)
├── candidate-1_implementer.json
├── candidate-1_reviewer.json       # decision + reasons + command + result
├── candidate-1_impl_output.txt
├── candidate-1_review_output.txt
├── candidate-2_*.json / *.txt
├── candidate-3_*.json / *.txt
└── summary.json                    # verdicts, pass/fail counts
```

Each reviewer JSON contains: candidate ID, implementation status, reviewer
status, PASS/FAIL, reviewer reasons, test command, test result, worktree, and
branch.

## 12. One-Command Execution

Everything is orchestrated by a single command:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run-fix-workflow.ps1
```

or on Unix:

```bash
bash scripts/run-fix-workflow.sh
```

Internally the script: validates prerequisites, loads `candidates.json`,
creates worktrees, launches implementers in parallel, waits, runs reviewers,
captures exit codes, prints a summary, and writes `results/summary.json`.

## 13. First Run

Observed RUN #1 (fresh):

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS

TOTAL
=====
PASS: 2
FAIL: 1
```

candidate-2 received FAIL with concrete reasons: the bug was not fixed
(formula unchanged), the test assertion was weakened to accept `100.2`, and
independent verification still demonstrated the bug. All three candidates got
their verdict; the process exited non-zero because one candidate failed
(per design, without blocking the others).

## 14. Second Run

The exact same command was executed a second time (RUN #2). The orchestrator
cleaned its own previous worktrees and branches, and reproduced identical
results:

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS

TOTAL
=====
PASS: 2
FAIL: 1
```

This proves one command repeats the whole workflow independently.

## 15. Fresh-Session Test

The same command was executed again from a **brand-new OS shell** (`cmd.exe`
spawning a fresh `powershell -NoProfile` process). No conversation, no agent
memory, and no prior shell state existed. The result was identical:

```
candidate-1   PASS
candidate-2   FAIL
candidate-3   PASS
```

Observation: **Fresh session has no previous conversational state.** The
workflow does not depend on any undocumented in-memory state, previous LLM
conversation, or assumptions from an earlier run. Every run derives
everything it needs from the repository itself (`candidates.json`, a freshly
captured baseline, worktree inspection, and reviewer exit codes). That is
exactly what makes it runnable from a fresh session.

## 16. Why This Is Currently an Engine

This workflow is an **ENGINE**, not a persistent **LOOP**:

```
ONE COMMAND
   |
   v
WORKFLOW RUN
   |
   v
RESULT
   |
   v
STOP
```

It starts only when someone (or something) invokes it, runs once, writes
results, and stops. Nothing wakes it up again, and nothing carries state
between runs. A fresh session does not automatically know what happened
previously — we proved that in the fresh-session test.

```
# ENGINE
workflow execution

# LOOP
workflow execution
+ heartbeat
+ persistent progress/state
```

## 17. What Is Needed to Become a Loop — HEARTBEAT

A **HEARTBEAT** is missing: something that triggers the workflow again.

Examples:

- scheduled trigger / cron / timer
- an external event (webhook, file change, commit)
- an in-session heartbeat loop

Conceptually:

```
HEARTBEAT
   |
   v
RUN WORKFLOW
   |
   v
HEARTBEAT
   |
   v
RUN WORKFLOW
   ...
```

Without a heartbeat the workflow runs only when a human or agent invokes it.

## 18. What Is Needed to Become a Loop — PROGRESS FILE

A **PROGRESS FILE** is the second missing piece. Agents must persist state
somewhere so a future run can understand what happened previously. Our
`results/summary.json` already captures one run's outcome; a persistent
progress file (e.g. `progress.json`) would record verdicts across runs:

```json
{
  "candidate-1": "PASS",
  "candidate-2": "FAIL",
  "candidate-3": "PASS"
}
```

With a heartbeat plus a progress file, a future run can read the previous
state and decide whether to proceed, retry failing candidates, or stop.

```
# ENGINE
workflow execution

# LOOP
workflow execution
+ heartbeat
+ persistent progress/state
```

## Project Layout

```
app/calculator.py          # the buggy/fixed code (tax + shipping bugs)
tests/test_calculator.py   # failing + regression tests
candidates.json            # machine-readable candidate manifest
TASKS.md                   # human-readable candidate descriptions
.skills/fix-bug/SKILL.md   # reusable fix skill
scripts/run-fix-workflow.ps1  # MAIN orchestrator (Windows/PowerShell)
scripts/run-fix-workflow.sh   # orchestrator (Unix/bash, & / wait)
scripts/implement_candidate.py  # per-candidate implementer/maker
scripts/review_candidate.py     # per-candidate reviewer/checker
results/                   # generated results (gitignored)
.worktrees/                # generated worktrees (gitignored)
docs/project-5-demo.md     # demonstration guide
```

## Git Safety

- Work only inside isolated worktrees; the main working tree is protected.
- The workflow only cleans up its own `fix/candidate-*` branches and
  `.worktrees/*`.
- Branches `fix/candidate-*` and worktrees are left in place after a run for
  inspection (see cleanup notes in the demo guide).
- The existing GitHub repository (`origin`) is reused; no new repository and
  no PRs are created.