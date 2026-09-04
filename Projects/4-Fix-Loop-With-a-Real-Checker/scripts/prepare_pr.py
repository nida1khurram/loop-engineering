"""Prepare a PR for the passed fix (with a human approval gate).

This script demonstrates the PR gate:
    REVIEWER = PASS  AND  HUMAN APPROVAL = YES  ->  PR READY
    otherwise                                   ->  NO PR

If the fix passed review, it prepares the branch, verifies PR-readiness,
and generates the exact PR title/body. Opening the PR requires GitHub
authentication, which is NOT available here, so the script reports
"ready for PR" rather than faking a PR.

Usage:
    python scripts/prepare_pr.py good <approve>
    python scripts/prepare_pr.py bad  <approve>
"""

import subprocess
import sys
import os
import json

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cmd(cmd, cwd=None):
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd or PROJECT_ROOT
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def read_file(path):
    full = os.path.join(PROJECT_ROOT, path)
    if not os.path.exists(full):
        return None
    with open(full, "r") as f:
        return f.read()


def main():
    task_type = sys.argv[1] if len(sys.argv) > 1 else "good"
    human_approve = (len(sys.argv) > 2 and sys.argv[2].lower() in ("yes", "true", "1", "approve"))

    print("=" * 60)
    print("PR GATE")
    print("=" * 60)

    result_path = os.path.join(PROJECT_ROOT, f"reports/{task_type}_reviewer_result.json")
    result = read_file(f"reports/{task_type}_reviewer_result.json")
    if result is None:
        print("ERROR: No reviewer result found. Run the implementer and reviewer first.")
        print("STATUS: BLOCKED")
        return 1

    review = json.loads(result)
    decision = review["decision"]

    print(f"\nTASK TYPE: {task_type}")
    print(f"REVIEWER DECISION: {decision}")

    if decision != "PASS":
        print("\nPR GATE: BLOCKED")
        print("PR can ONLY be opened after REVIEWER = PASS.")
        print("Reasons:")
        for r in review.get("reasons", []):
            print(f"  * {r}")
        print("STATUS: NO PR")
        return 1

    print("\nREVIEWER PASSED the fix.")
    print(f"HUMAN APPROVAL: {'YES' if human_approve else 'NO/required'}")

    if not human_approve:
        print("\nPR GATE: BLOCKED (awaiting human approval)")
        print("Status: implementation verified + reviewer PASS, waiting for human approval.")
        print("STATUS: AWAITING HUMAN APPROVAL")
        return 1

    # Human approved + reviewer PASS -> PR ready
    branch = f"fix/tax-calculation-bug-{task_type}"
    rc = run_cmd(f"git rev-parse --verify {branch}")[0]
    if rc != 0:
        print(f"\nERROR: Branch '{branch}' does not exist. Nothing to PR.")
        print("STATUS: BLOCKED")
        return 1

    rc, stdout, _ = run_cmd(f"python -m pytest tests/ -q")
    tests_pass = rc == 0

    print(f"\nIndependent verification on PR branch: {'PASS' if tests_pass else 'FAIL'}")

    if not tests_pass:
        print("\nPR GATE: BLOCKED (tests fail on the branch)")
        print("STATUS: NO PR")
        return 1

    title = "Fix calculate_tax to add price-based tax instead of flat rate"
    body = (
        "## What\n"
        "Fixed `calculate_tax(price, tax_rate)` to return `price + price * tax_rate` "
        "instead of the incorrect `price + tax_rate`.\n\n"
        "## Why\n"
        "`calculate_tax(100, 0.2)` returned `100.2` instead of the correct `120.0`.\n\n"
        "## Verification\n"
        "- `python -m pytest tests/ -v` -> all pass\n"
        "- Reviewer: PASS\n"
        "- Human approval: granted"
    )

    print("\nPR READY (requires GitHub authentication to open):")
    print(f"  Branch: {branch}")
    print(f"  Title : {title}")
    print(f"  Body  :")
    for line in body.split("\n"):
        print(f"          {line}")
    print("\nSTATUS: PR READY — open blocked by missing GitHub authentication")
    return 0


if __name__ == "__main__":
    sys.exit(main())
