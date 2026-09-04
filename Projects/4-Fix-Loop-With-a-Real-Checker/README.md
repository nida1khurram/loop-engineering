# A Fix Loop With a Real Checker

A complete demonstration of a **Maker-Checker fix loop** with a real bug, an
isolated worktree/branch, a separate reviewer agent, a human gate, and a
deliberately-bad-fix rejection test.

## What This Project Demonstrates

Loop Engineering concepts:

- **Worktree** — the implementer works in an isolated branch, never directly on `main`.
- **Skill** — a reusable fix skill guides the implementer.
- **Maker-Checker** — a separate implementer (maker) and reviewer (checker).
- **PASS/FAIL verification** — the reviewer independently verifies the actual code.
- **Retry/fix loop** — FAIL feedback returns to the implementer.
- **Human gate** — a PR is only prepared/opened after human approval.
- **Stopping conditions** — no endless retries.
- **Deliberately bad fix detection** — a checker that approves everything is not a checker.

## The Real Bug

`app/calculator.py` — `calculate_tax(price, tax_rate)` incorrectly returns

```python
     return price + tax_rate          # WRONG
```

instead of

```python
     return price + price * tax_rate  # CORRECT
```

So `calculate_tax(100, 0.2)` returns `100.2` instead of the correct `120.0`.

## How the Bug Is Reproduced

Run the test suite:

```bash
python -m pytest tests/ -v
```

Four tests fail:

```
FAILED tests/test_calculator.py::TestCalculateTax::test_basic_tax
FAILED tests/test_calculator.py::TestCalculateTax::test_full_tax
FAILED tests/test_calculator.py::TestCalculateTax::test_small_price
FAILED tests/test_calculator.py::TestCalculateTax::test_zero_price
```

## The Fix

`return price + tax_rate` → `return price + price * tax_rate`. This is the
smallest safe change; no unrelated files are touched.

## The Implementer (Maker)

`scripts/implement.py`

Responsible for implementing the fix only. The implementer:

1. Reads the task (`TASK.md`).
2. Reads the fix skill (`.skills/fix-bug/SKILL.md`).
3. Reproduces the bug.
4. Diagnoses the root cause.
5. Implements the fix.
6. Runs tests.
7. Reviews its own diff.
8. Returns a concise report to `reports/<type>_implementer_report.json`.

The implementer **never** creates or merges a PR directly.

## Worktree / Branch Isolation

`scripts/implement.py` creates an isolated branch:

```
fix/tax-calculation-bug-<good|bad>
```

The `main` working tree stays clean and protected. The implementer modifies
only the isolated branch.

## The Fix Skill

`.skills/fix-bug/SKILL.md`

A short reusable skill covering: understand the bug → reproduce → locate root
cause → smallest safe change → regression test → run tests → review diff →
report.

## The Reviewer (Checker)

`scripts/review.py`

The reviewer does **not** trust the implementer's report blindly. It:

- **A.** Checks the requirement is actually solved.
- **B.** Checks a regression test proves the expected behavior.
- **C.** Checks existing behavior isn't broken (reruns tests independently).
- **D.** Checks scope — no unrelated files changed.
- **E.** Checks code quality.
- **F.** Checks for weakened assertions, deleted/skipped tests, changed expected
      values, unrelated refactors, or hacks.
- **G.** Independently verifies by running the tests itself.

It returns exactly one decision: **PASS** or **FAIL**, with concrete reasons.

## FAIL Feedback Loop

When the reviewer returns FAIL, the reasons are written to
`reports/<type>_reviewer_result.json`. The implementer can revise and resubmit.

## Stopping Condition

Retries/cycles are capped. If the maximum is reached without PASS:

```
STOPPED: maximum review attempts reached.
```

## Human Gate

A PR may only be prepared/opened after `REVIEWER = PASS` **and** explicit human
approval. See `scripts/prepare_pr.py`.

## PR Gate

Only this state proceeds toward a PR:

```
IMPLEMENTATION VERIFIED  +  REVIEWER = PASS  +  HUMAN APPROVAL = YES
```

Opening the PR requires GitHub authentication, which is **not** available in
this environment. Instead the script prepares the branch, verifies it is PR-ready,
and prints the exact PR title/body, clearly stating PR creation is blocked by
missing authentication. It never fakes a PR.

## Deliberately Bad Fix Test

After proving the good fix gets PASS, the **same reviewer** is run against a
deliberately bad fix that:

- changes the test expectation to `100.2` (the buggy output) instead of fixing
  the bug, and
- leaves the broken formula in place.

This is superficially plausible but objectively wrong. The reviewer must return
**FAIL** with concrete reasons, because the actual bug is unfixed and
independent verification still shows incorrect behavior — not because of any
special "bad fix" rule.

## Demonstration

```bash
python scripts/demo.py
```

Expected output:

```
SCENARIO 1: GOOD FIX
IMPLEMENTER -> REVIEWER -> PASS -> PR READY

SCENARIO 2: BAD FIX
IMPLEMENTER -> REVIEWER -> FAIL -> NO PR

ALL SCENARIOS BEHAVED CORRECTLY
GOOD FIX -> PASS | BAD FIX -> FAIL
```

## Evidence

Real runs produced:

```
GOOD FIX -> PASS    (reviewer: DECISION: PASS, all tests pass)
BAD FIX  -> FAIL    (reviewer: DECISION: FAIL, reasons listed)
```

Bad fix FAIL reasons observed:

- The fix does not appear to change the tax calculation formula.
- Some tests are still failing after the fix.
- Test assertion was weakened to match broken behavior.
- Test expects the buggy output (100.2) instead of the correct output (120.0).
- Independent verification still demonstrates incorrect behavior.

## Project Layout

```
app/calculator.py          # the buggy/fixed code
tests/test_calculator.py   # failing + regression tests
TASK.md                    # the bug task specification
.skills/fix-bug/SKILL.md   # the reusable fix skill
scripts/implement.py       # the maker / implementer agent
scripts/review.py          # the checker / reviewer agent
scripts/demo.py            # run both scenarios end-to-end
scripts/prepare_pr.py      # PR gate with human approval
README.md                  # this documentation
```

## Test Command

```bash
python -m pytest tests/ -v
```

## Git Safety

The `main` branch is protected. All work happens on isolated
`fix/tax-calculation-bug-*` branches, and those branches are cleaned up at the
end of the demonstration. Your work on `main` is never reset or destroyed.
