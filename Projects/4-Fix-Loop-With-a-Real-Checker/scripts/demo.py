"""Demo script for the Fix Loop with Real Checker workflow.

Demonstrates two scenarios:
  Scenario 1 (Good Fix): IMPLEMENTER -> REVIEWER -> PASS -> PR READY
  Scenario 2 (Bad Fix):  IMPLEMENTER -> REVIEWER -> FAIL -> NO PR

Usage:
    python scripts/demo.py
"""

import subprocess
import sys
import os
import json
import shutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cmd(cmd, cwd=None):
    """Run a shell command."""
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd or PROJECT_ROOT
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def read_file(path):
    """Read a file."""
    full = os.path.join(PROJECT_ROOT, path)
    with open(full, "r") as f:
        return f.read()


def write_file(path, content):
    """Write a file."""
    full = os.path.join(PROJECT_ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(content)


def reset_to_clean():
    """Reset the repo to a clean state on main."""
    run_cmd("git checkout main")
    run_cmd("git reset --hard HEAD")
    run_cmd("git clean -fd app tests 2>$null")
    remove_pycache()
    reports_dir = os.path.join(PROJECT_ROOT, "reports")
    if os.path.isdir(reports_dir):
        for f in os.listdir(reports_dir):
            os.remove(os.path.join(reports_dir, f))


def remove_pycache():
    """Remove __pycache__ directories that could pollute the diff."""
    for root, dirs, files in os.walk(PROJECT_ROOT):
        for d in dirs:
            if d == "__pycache__":
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)


def delete_branches(pattern):
    """Delete fix branches."""
    rc, stdout, _ = run_cmd("git branch --list")
    for branch in stdout.split("\n"):
        branch = branch.strip().lstrip("* ")
        if pattern in branch:
            run_cmd(f"git branch -D {branch}")


def scenario_1_good_fix():
    """Scenario 1: Good fix -> PASS."""
    print("\n" + "=" * 70)
    print("SCENARIO 1: GOOD FIX")
    print("Expected: IMPLEMENTER -> REVIEWER -> PASS -> PR READY")
    print("=" * 70)

    reset_to_clean()
    delete_branches("fix/tax-calculation-bug")

    print("\n--- STEP 1: Implementer applies GOOD fix ---")
    rc, stdout, stderr = run_cmd("python scripts/implement.py good")
    print(stdout)
    if stderr:
        print(stderr)

    print("\n--- STEP 2: Reviewer checks the fix ---")
    rc, stdout, stderr = run_cmd("python scripts/review.py good")
    print(stdout)
    if stderr:
        print(stderr)

    result_path = os.path.join(PROJECT_ROOT, "reports/good_reviewer_result.json")
    with open(result_path, "r") as f:
        result = json.load(f)

    decision = result["decision"]
    print(f"\n>>> SCENARIO 1 RESULT: {decision}")
    print(f">>> PR READY: {decision == 'PASS'}")

    return decision


def scenario_2_bad_fix():
    """Scenario 2: Bad fix -> FAIL."""
    print("\n" + "=" * 70)
    print("SCENARIO 2: BAD FIX")
    print("Expected: IMPLEMENTER -> REVIEWER -> FAIL -> NO PR")
    print("=" * 70)

    reset_to_clean()
    delete_branches("fix/tax-calculation-bug")

    print("\n--- STEP 1: Implementer applies BAD fix ---")
    rc, stdout, stderr = run_cmd("python scripts/implement.py bad")
    print(stdout)
    if stderr:
        print(stderr)

    print("\n--- STEP 2: Reviewer checks the fix ---")
    rc, stdout, stderr = run_cmd("python scripts/review.py bad")
    print(stdout)
    if stderr:
        print(stderr)

    result_path = os.path.join(PROJECT_ROOT, "reports/bad_reviewer_result.json")
    with open(result_path, "r") as f:
        result = json.load(f)

    decision = result["decision"]
    reasons = result.get("reasons", [])
    print(f"\n>>> SCENARIO 2 RESULT: {decision}")
    print(f">>> PR BLOCKED: {decision == 'FAIL'}")
    if reasons:
        print(f">>> REASONS:")
        for r in reasons:
            print(f"    * {r}")

    return decision


def main():
    """Run both scenarios."""
    print("=" * 70)
    print("FIX LOOP WITH REAL CHECKER — DEMONSTRATION")
    print("=" * 70)

    os.makedirs(os.path.join(PROJECT_ROOT, "reports"), exist_ok=True)

    decision1 = scenario_1_good_fix()
    decision2 = scenario_2_bad_fix()

    print("\n" + "=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)
    print(f"  Scenario 1 (Good Fix):  {decision1} {'PASS' if decision1 == 'PASS' else 'UNEXPECTED'}")
    print(f"  Scenario 2 (Bad Fix):   {decision2} {'FAIL' if decision2 == 'FAIL' else 'UNEXPECTED'}")
    print()

    if decision1 == "PASS" and decision2 == "FAIL":
        print("  ALL SCENARIOS BEHAVED CORRECTLY")
        print("  GOOD FIX -> PASS | BAD FIX -> FAIL")
    else:
        print("  SCENARIO(S) DID NOT BEHAVE AS EXPECTED")
        print("  Reviewer needs hardening.")

    print("=" * 70)

    reset_to_clean()
    delete_branches("fix/tax-calculation-bug")

    return 0 if (decision1 == "PASS" and decision2 == "FAIL") else 1


if __name__ == "__main__":
    sys.exit(main())
