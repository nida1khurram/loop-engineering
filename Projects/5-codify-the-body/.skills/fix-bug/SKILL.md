# Fix Bug Skill

Reusable skill for implementing bug fixes.

## Workflow

1. **Read the task** -- Understand the bug description, expected behavior, and current behavior.
2. **Reproduce the failure** -- Run the failing test/command to confirm the bug exists.
3. **Locate root cause** -- Find the exact line(s) causing the incorrect behavior.
4. **Make the smallest safe change** -- Fix only the root cause. Do not refactor, reformat, or touch unrelated code.
5. **Add/update regression test** -- Ensure a test proves the fix works. If a failing test already exists, verify it now passes.
6. **Run the test suite** -- Run `python -m pytest tests/ -v` to confirm all tests pass.
7. **Review the diff** -- Run `git diff` and verify only the intended change was made.
8. **Report** -- Summarize exactly what was changed and how it was verified.

## Rules

- Do NOT modify unrelated files.
- Do NOT add comments unless asked.
- Do NOT weaken assertions or delete tests.
- Do NOT change expected test values to match broken behavior.
- Keep the fix minimal and focused.
- If the fix is uncertain, stop and report uncertainty.

## Verification Checklist

- [ ] Failing test now passes
- [ ] All other tests still pass
- [ ] Diff is minimal and focused
- [ ] No unrelated changes
