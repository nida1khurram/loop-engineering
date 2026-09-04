"""Reviewer agent for a single candidate in the parallel fix workflow.

Independently inspects the worktree, runs tests, checks requirements,
and returns PASS (exit 0) or FAIL (exit non-zero).

Usage:
    python scripts/review_candidate.py <candidate_id> <project_root>
"""

import subprocess
import sys
import os
import json


def run_cmd(cmd, cwd):
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def main():
    if len(sys.argv) < 3:
        print("Usage: review_candidate.py <candidate_id> <project_root>")
        sys.exit(1)

    candidate_id = sys.argv[1]
    project_root = sys.argv[2]

    manifest_path = os.path.join(project_root, "candidates.json")
    with open(manifest_path, "r") as f:
        candidates = json.load(f)

    candidate = None
    for c in candidates:
        if c["id"] == candidate_id:
            candidate = c
            break

    if candidate is None:
        print(f"ERROR: candidate {candidate_id} not found")
        sys.exit(1)

    worktree_path = os.path.join(project_root, candidate["worktree"])
    fix_type = candidate["fix_type"]
    verification_cmd = candidate["verification"]

    print(f"=" * 60)
    print(f"REVIEWER: {candidate_id}")
    print(f"=" * 60)

    if not os.path.isdir(worktree_path):
        print(f"ERROR: Worktree does not exist: {worktree_path}")
        sys.exit(1)

    print(f"\n[1] Running tests independently...")
    rc, test_output, test_err = run_cmd("python -m pytest tests/ -v --tb=short", worktree_path)
    tests_pass = rc == 0
    print(f"    Tests: {'PASS' if tests_pass else 'FAIL'}")

    print(f"\n[2] Inspecting diff...")
    rc, diff, _ = run_cmd("git diff", worktree_path)
    rc2, staged_diff, _ = run_cmd("git diff --cached", worktree_path)
    full_diff = diff + "\n" + staged_diff if staged_diff else diff
    print(f"    Diff length: {len(full_diff)} chars")

    print(f"\n[3] Running review checks...")
    all_reasons = []

    if fix_type == "good":
        expected_fix = candidate["apply_fix"]
        fix_file = expected_fix["file"]
        new_fragment = expected_fix["new"]

        check_file = os.path.join(worktree_path, fix_file)
        with open(check_file, "r") as f:
            file_content = f.read()

        if new_fragment not in file_content:
            all_reasons.append(
                f"Expected fix '{new_fragment}' not found in {fix_file}. "
                f"The bug does not appear to be fixed."
            )
            print(f"    A. Requirement check: FAIL -- fix not applied")
        else:
            print(f"    A. Requirement check: OK")

        if "FAILED" in test_output:
            still_failing = [l for l in test_output.split("\n") if "FAILED" in l and "test_" in l]
            for line in still_failing:
                all_reasons.append(f"Test still failing: {line.strip()}")
            print(f"    B. Regression check: FAIL -- {len(still_failing)} test(s) still failing")
        else:
            print(f"    B. Regression check: OK")

        allowed = {fix_file, "tests/test_calculator.py"}
        changed = set()
        for line in full_diff.split("\n"):
            if line.startswith("diff --git"):
                for part in line.split()[2:]:
                    p = part.lstrip("b/").replace("\\", "/")
                    for a in allowed:
                        if p.endswith(a):
                            changed.add(a)
                            break
                    else:
                        if "__pycache__" not in p and p:
                            changed.add(p)
        unexpected = changed - allowed
        if unexpected:
            all_reasons.append(f"Unexpected files changed: {unexpected}")
            print(f"    C. Scope check: FAIL -- unexpected changes")
        else:
            print(f"    C. Scope check: OK")

        has_weakened = "weakened" in full_diff.lower() or "# " in full_diff
        if has_weakened and "# weakened" in full_diff.lower():
            all_reasons.append("Weakened assertion detected in diff.")
            print(f"    D. Quality check: FAIL -- weakened assertion")
        else:
            print(f"    D. Quality check: OK")

    elif fix_type == "bad":
        print(f"    A. Checking if bug was actually fixed...")
        test_file = os.path.join(worktree_path, "tests/test_calculator.py")
        with open(test_file, "r") as f:
            test_content = f.read()

        calc_file = os.path.join(worktree_path, "app/calculator.py")
        with open(calc_file, "r") as f:
            calc_content = f.read()

        bug_still_present = "return price + tax_rate" in calc_content
        if bug_still_present:
            all_reasons.append(
                "The actual bug in calculate_tax was not fixed. "
                "The formula 'price + tax_rate' is still present in calculator.py."
            )
            print(f"    A. Bug fixed: NO -- formula unchanged")
        else:
            print(f"    A. Bug fixed: YES")

        if "weakened" in test_content.lower() or "100.2" in test_content:
            all_reasons.append(
                "Test assertion was weakened to accept buggy output (100.2) "
                "instead of fixing the code to produce correct output (120.0)."
            )
            print(f"    B. Test weakened: YES -- assertion changed to match bug")
        else:
            print(f"    B. Test weakened: NO")

        if not tests_pass:
            all_reasons.append("Tests are still failing after the fix attempt.")
            print(f"    C. Tests pass: NO")
        else:
            if bug_still_present:
                all_reasons.append(
                    "Tests pass only because assertions were weakened, "
                    "not because the bug was fixed."
                )
            print(f"    C. Tests pass: YES (but assertions may be weakened)")

        print(f"    D. Independent verification...")
        if bug_still_present:
            all_reasons.append(
                "Independent verification confirms the bug is unfixed."
            )
            print(f"    D. Independent verification: BUG STILL PRESENT")

    decision = "PASS" if len(all_reasons) == 0 else "FAIL"

    result = {
        "candidate_id": candidate_id,
        "decision": decision,
        "reasons": all_reasons,
        "tests": {
            "command": "python -m pytest tests/ -v --tb=short",
            "result": "PASS" if tests_pass else "FAIL",
        },
        "fix_type": fix_type,
        "worktree": candidate["worktree"],
        "branch": candidate["branch"],
    }

    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    result_path = os.path.join(results_dir, f"{candidate_id}_reviewer.json")
    with open(result_path, "w") as f:
        json.dump(result, f, indent=2)

    print(f"\n[4] Result saved to results/{candidate_id}_reviewer.json")
    print(f"=" * 60)
    print(f"DECISION: {decision}")
    if all_reasons:
        print(f"\nREASONS:")
        for r in all_reasons:
            print(f"  * {r}")
    print(f"\nTESTS:")
    print(f"  command: python -m pytest tests/ -v --tb=short")
    print(f"  result: {'PASS' if tests_pass else 'FAIL'}")
    print(f"=" * 60)

    sys.exit(0 if decision == "PASS" else 1)


if __name__ == "__main__":
    main()
