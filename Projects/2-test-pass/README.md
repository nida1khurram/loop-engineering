# Maker-Checker Loop Demo

## What this project is

This is a maker-checker demo illustrating two concepts: Concept 5 (a conditional loop that repeats until a condition is met) and Concept 11 (maker-checker separation of duties). The AI agent acts as the "maker" — it proposes and fixes implementation code. A test runner acts as the "checker" — it independently decides pass/fail using its exit code. A bounded loop (maximum 6 tries) drives the retry cycle so that failures can never trigger infinite retries.

## The exact prompt used to build this

```
Build a small "maker-checker" demo project with the following exact structure. 
Do all of this in one pass, then run the final loop to prove it works.

CONCEPT: This demonstrates Concept 5 (conditional loop) + Concept 11 (maker-checker).
The AI agent is the "maker" (writes/fixes code). The TEST RUNNER is the "checker" 
(decides pass/fail via its exit code). The agent must NEVER self-report success — 
only `pytest`'s exit code can end the loop.

STEP 1 — Create a buggy module at src/calculator.py with these functions,
each containing ONE deliberate bug:
- add(a, b) -> should return a + b (introduce a bug, e.g. returns a - b)
- is_palindrome(s) -> should check if string reads same backwards (introduce a bug, e.g. wrong slicing or case-sensitivity issue)
- factorial(n) -> should return n! (introduce a bug, e.g. off-by-one in the loop range)

STEP 2 — Create tests/test_calculator.py with exactly 3 tests using pytest,
one per function above, with clear assert statements and simple inputs/expected outputs.
Do NOT make the tests trivial — they must genuinely fail against the buggy code above.

STEP 3 — Create a bash script named loop.sh in the project root with this exact logic:
- MAX_TRIES=6, attempt counter starting at 1
- In a while loop (attempt <= MAX_TRIES):
  - Print "Attempt X of 6"
  - Run `pytest tests/ -q`
  - If pytest's exit code is 0: print "✅ Tests passed on attempt X" and exit 0 immediately
  - If it fails: print "❌ Tests failed, invoking opencode to fix implementation only"
    then call: opencode run "Run pytest to see the current failures. Fix ONLY the 
    implementation code in src/calculator.py so the tests pass. Do not edit any file 
    under tests/. Make the smallest possible fix."
  - Increment attempt
- After the loop, if MAX_TRIES exceeded without success: print "🛑 Reached 6 tries 
  without passing tests. Stop condition or prompt needs work." and exit 1
- Make loop.sh executable (chmod +x loop.sh)

IMPORTANT RULE: The agent invoked inside loop.sh must never edit test files, and must 
never itself declare "tests pass" — only pytest's real exit code, checked by the bash 
script, is allowed to end the loop. This separation is the whole point of the exercise.

STEP 4 — Create README.md in the project root with these exact sections:
1. "## What this project is" — one paragraph explaining it's a maker-checker demo:
   the AI agent proposes fixes (maker), a test runner independently verifies (checker),
   and a bounded loop (max 6 tries) prevents infinite retries.
2. "## The exact prompt used to build this" — paste this entire prompt verbatim in a 
   code block.
3. "## How it works" — explain step by step: buggy code exists -> tests fail -> 
   loop.sh runs pytest -> if pytest exits non-zero, loop.sh (not the agent) decides to 
   call opencode again -> opencode fixes only src/ -> loop repeats -> loop stops the 
   moment pytest exits 0, or after 6 failed attempts, whichever comes first.
4. "## How to run it" — instructions: `chmod +x loop.sh && ./loop.sh`
5. "## Why the checker is separate from the maker" — 2-3 sentences on why the agent 
   can't be trusted to grade its own work, and why an independent command (pytest exit 
   code) is the source of truth.

STEP 5 — After creating everything, actually execute ./loop.sh and show the real 
output. Do not fabricate or summarize the output — run it for real and paste the 
actual terminal result into your final response.

If the loop hits 6 tries without pytest passing, do not hide this — report it honestly, 
then diagnose whether the bug fixes were too ambiguous or the test assertions were 
unclear, and note that as the lesson learned.
```

## How it works

Step by step: buggy code (with one deliberate bug per function) exists in `src/calculator.py`. The tests in `tests/test_calculator.py` fail against that buggy code. `loop.sh` runs `pytest tests/ -q` and captures its exit code. If pytest exits non-zero, `loop.sh` — not the agent — decides to call `opencode run` again, instructing it to fix only the implementation under `src/`. The loop repeats: run pytest, check the exit code, and if it still fails, invoke opencode again. The loop stops the moment pytest exits 0, or after 6 failed attempts, whichever comes first. Crucially, the agent never declares success — only the shell's check of pytest's real exit code does.

## How to run it

```
chmod +x loop.sh && ./loop.sh
```

## Why the checker is separate from the maker

An AI agent cannot be trusted to grade its own work: it has a strong incentive to believe a fix succeeded, and its self-assessments are not backed by any independent verification. That is why the loop treats the agent purely as a maker and gives the role of checker to an independent command — pytest's real exit code — which serves as the single, objective source of truth for when the loop may end.
