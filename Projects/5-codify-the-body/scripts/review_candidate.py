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
import re


def run_cmd(cmd, cwd):
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def extract_failing_ids(output):
    """Extract failing test node IDs from pytest -v output."""
    ids = set()
    for line in output.split("\n"):
        if "FAILED" in line:
            for m in re.findall(r"([-\w/\\]+\.py::[\w]+::[\w]+)", line):
                nid = m.replace("\\", "/")
                if nid.startswith("tests/"):
                    ids.add(nid)
                elif "/tests/" in nid:
                    ids.add(nid.split("/tests/", 1)[1])
                else:
                    ids.add(nid)
    return ids


def load_baseline(baseline_file):
    """Load baseline failing node IDs saved by the orchestrator."""
    if not baseline_file or not os.path.exists(baseline_file):
        return set()
    with open(baseline_file) as f:
        return {line.strip() for line in f if line.strip()}


def main():
    if len(sys.argv) < 3:
        print("Usage: review_candidate.py <candidate_id> <project_root> [baseline_failures.txt]")
        sys.exit(1)

    candidate_id = sys.argv[1]
    project_root = sys.argv[2]
    baseline_file = sys.argv[3] if len(sys.argv) > 3 else None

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
    gprefix_rc, gprefix, gerr = run_cmd("git rev-parse --show-prefix", project_root)
    rel_project = gprefix.strip().replace("/", os.sep).replace("\\", os.sep)
    candidate_root = os.path.join(worktree_path, rel_project) if rel_project else worktree_path
    fix_type = candidate["fix_type"]
    verification_cmd = candidate["verification"]

    print(f"=" * 60)
    print(f"REVIEWER: {candidate_id}")
    print(f"=" * 60)
    print(f"  Candidate root: {candidate_root}")

    if not os.path.isdir(candidate_root):
        print(f"ERROR: Candidate root does not exist: {candidate_root}")
        sys.exit(1)

    print(f"\n[1] Running tests independently...")
    rc, test_output, test_err = run_cmd("python -m pytest tests/ -v --tb=short", candidate_root)
    tests_pass = rc == 0
    print(f"    Tests: {'PASS' if tests_pass else 'FAIL'}")

    print(f"\n[2] Inspecting diff...")
    rc, diff, _ = run_cmd("git diff", candidate_root)
    rc2, staged_diff, _ = run_cmd("git diff --cached", candidate_root)
    full_diff = diff + "\n" + staged_diff if staged_diff else diff
    print(f"    Diff length: {len(full_diff)} chars")

    print(f"\n[3] Running review checks...")
    all_reasons = []
    baseline = load_baseline(baseline_file)
    failing_now = extract_failing_ids(test_output)
    new_failures = failing_now - baseline

    print(f"    Running scoped verification: {verification_cmd}")
    v_rc, v_out, v_err = run_cmd(verification_cmd + " --tb=short", candidate_root)
    scoped_pass = v_rc == 0
    print(f"    Scoped verification: {'PASS' if scoped_pass else 'FAIL'} (exit {v_rc})")

    if fix_type == "good":
        expected_fix = candidate["apply_fix"]
        fix_file = expected_fix["file"]
        new_fragment = expected_fix["new"]

        check_file = os.path.join(candidate_root, fix_file)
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

        if not scoped_pass:
            all_reasons.append(
                f"Scoped verification command failed: '{verification_cmd}' (exit {v_rc}). "
                f"The candidate's own behavior is not verified."
            )
            print(f"    B. Scoped verification check: FAIL")
        else:
            print(f"    B. Scoped verification check: OK")

        if new_failures:
            for nid in sorted(new_failures):
                all_reasons.append(
                    f"Previously-passing test is now failing: {nid}. "
                    f"The change broke existing behavior."
                )
            print(f"    C. Existing behavior check: FAIL -- {len(new_failures)} newly failing test(s)")
        else:
            print(f"    C. Existing behavior check: OK (no new failures beyond baseline)")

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
            print(f"    D. Scope check: FAIL -- unexpected changes")
        else:
            print(f"    D. Scope check: OK")

        if "# weakened" in full_diff.lower():
            all_reasons.append("Weakened assertion detected in diff.")
            print(f"    E. Quality check: FAIL -- weakened assertion")
        else:
            print(f"    E. Quality check: OK")

        if new_fragment in file_content and scoped_pass and not new_failures:
            print(f"    F. Independent verification: OK -- fix present, scoped tests pass, no new breakage")

    elif fix_type == "bad":
        print(f"    A. Checking if bug was actually fixed...")
        test_file = os.path.join(candidate_root, "tests/test_calculator.py")
        with open(test_file, "r") as f:
            test_content = f.read()

        calc_file = os.path.join(candidate_root, "app/calculator.py")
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

        if not scoped_pass:
            all_reasons.append(
                f"Scoped verification command still fails: '{verification_cmd}' (exit {v_rc}). "
                f"The requirements of the candidate are not met."
            )
            print(f"    C. Scoped verification: FAIL (exit {v_rc})")
        else:
            if bug_still_present:
                all_reasons.append(
                    "Scoped tests pass only because assertions were weakened, "
                    "not because the bug was fixed."
                )
            print(f"    C. Scoped verification: PASS (likely via weakened assertions)")

        if new_failures:
            for nid in sorted(new_failures):
                all_reasons.append(
                    f"Previously-passing test is now failing: {nid}. "
                    f"The change broke existing behavior."
                )
            print(f"    D. Existing behavior check: FAIL -- {len(new_failures)} newly failing test(s)")
        else:
            print(f"    D. Existing behavior check: OK (no new failures beyond baseline)")

        print(f"    E. Independent verification...")
        if bug_still_present:
            all_reasons.append(
                "Independent verification confirms the bug is unfixed."
            )
            print(f"    E. Independent verification: BUG STILL PRESENT")

    decision = "PASS" if len(all_reasons) == 0 else "FAIL"

    result = {
        "candidate_id": candidate_id,
        "decision": decision,
        "reasons": all_reasons,
        "tests": {
            "command": "python -m pytest tests/ -v --tb=short",
            "result": "PASS" if tests_pass else "FAIL",
        },
        "scoped_verification": {
            "command": verification_cmd,
            "result": "PASS" if scoped_pass else "FAIL",
            "exit_code": v_rc,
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
