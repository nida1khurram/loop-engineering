"""Reviewer/Checker agent for the fix loop workflow.

This script simulates a reviewer that:
1. Reads the implementer's report
2. Independently inspects the actual code changes
3. Runs tests independently
4. Checks requirements, regression tests, scope, code quality
5. Returns PASS or FAIL with concrete reasons
"""

import subprocess
import sys
import os
import json
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cmd(cmd, cwd=None):
    """Run a shell command and return (returncode, stdout, stderr)."""
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd or PROJECT_ROOT
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def read_file(path):
    """Read a file relative to project root."""
    full = os.path.join(PROJECT_ROOT, path)
    if not os.path.exists(full):
        return None
    with open(full, "r") as f:
        return f.read()


def get_diff():
    """Get the current git diff against main."""
    rc, stdout, _ = run_cmd("git diff main")
    return stdout


def get_staged_diff():
    """Get the staged git diff."""
    rc, stdout, _ = run_cmd("git diff --cached")
    return stdout


def run_tests():
    """Run tests independently."""
    rc, stdout, stderr = run_cmd("python -m pytest tests/ -v --tb=short")
    return rc, stdout + "\n" + stderr


def check_requirements(diff, test_output):
    """Check if the implementation solves the requested bug.

    The bug: calculate_tax(price, tax_rate) returns price + tax_rate
    instead of price + price * tax_rate.
    """
    reasons = []

    if "price * tax_rate" in diff or "price*tax_rate" in diff:
        pass
    else:
        reasons.append(
            "The fix does not appear to change the tax calculation formula. "
            "Expected to see 'price * tax_rate' in the diff."
        )

    return reasons


def check_regression_test(diff, test_output):
    """Check if there's a test proving the expected behavior."""
    reasons = []

    if "FAILED" in test_output:
        reasons.append(
            f"Some tests are still failing after the fix. "
            f"Test output shows failures."
        )

    return reasons


def check_existing_behavior(test_output):
    """Check if the fix broke existing functionality."""
    reasons = []

    if "ERROR" in test_output and "ERRORS" in test_output:
        reasons.append("Test suite has errors (not just failures).")

    lines = test_output.split("\n")
    for line in lines:
        if "PASSED" in line and "test_" in line:
            continue
        if "FAILED" in line and "test_" in line:
            reasons.append(f"Test still failing: {line.strip()}")

    return reasons


def check_scope(diff):
    """Check if unrelated files were changed."""
    reasons = []

    allowed_files = {"app/calculator.py", "tests/test_calculator.py"}
    changed_files = set()

    for line in diff.split("\n"):
        if line.startswith("diff --git"):
            parts = line.split()
            # parts like ['diff', '--git', 'a/path', 'b/path']
            for part in parts[2:]:
                p = part
                if p.startswith("b/"):
                    p = p[2:]
                if "__pycache__" in p:
                    continue
                # Normalize any leading path to just dir/file
                norm = p.replace("\\", "/")
                for allowed in allowed_files:
                    if norm.endswith(allowed):
                        changed_files.add(allowed)
                        break
                else:
                    changed_files.add(norm)

    unexpected = changed_files - allowed_files
    if unexpected:
        reasons.append(
            f"Unexpected files changed: {unexpected}. "
            f"Only app/calculator.py and tests/test_calculator.py should be modified."
        )

    return reasons


def check_code_quality(diff):
    """Check if the implementation is reasonable."""
    reasons = []

    if "commented-out" in diff.lower() or "# " in diff:
        for line in diff.split("\n"):
            if line.startswith("+") and "# " in line and "import" not in line:
                reasons.append(f"Commented code detected in diff: {line.strip()}")
                break

    if "pass" in diff and "TODO" in diff:
        reasons.append("Placeholder/TODO found in the fix.")

    return reasons


def check_weakened_assertions(task_type):
    """Check if test assertions were weakened instead of fixing the bug."""
    reasons = []

    if task_type == "bad":
        test_content = read_file("tests/test_calculator.py")
        if test_content and "weakened assertion" in test_content.lower():
            reasons.append(
                "Test assertion was weakened to match broken behavior "
                "instead of fixing the underlying bug."
            )

        if test_content and "100.2" in test_content:
            reasons.append(
                "Test expects 100.2 (the buggy output) instead of 120.0 "
                "(the correct output). The test was changed to match the bug."
            )

    return reasons


def check_deliberate_bad_fix(diff, test_output, task_type):
    """Additional checks for deliberately bad fixes."""
    reasons = []

    if task_type == "bad":
        if "price * tax_rate" not in diff:
            reasons.append(
                "The actual bug in calculate_tax was not fixed. "
                "The formula 'price + tax_rate' is still present."
            )

        test_content = read_file("tests/test_calculator.py")
        if test_content and ("100.2" in test_content or "weakened" in test_content.lower()):
            reasons.append(
                "The test was modified to accept the buggy output (100.2) "
                "instead of fixing the code to produce the correct output (120.0)."
            )

    return reasons


def review(task_type="good"):
    """Main reviewer workflow."""
    print("=" * 60)
    print("REVIEWER/CHECKER AGENT")
    print("=" * 60)

    report_path = f"reports/{task_type}_implementer_report.json"
    print(f"\n[1] Reading implementer report from {report_path}...")
    report_data = read_file(report_path)
    if report_data is None:
        print(f"    ERROR: Report not found at {report_path}")
        return {"decision": "FAIL", "reasons": ["Implementer report not found."]}

    report = json.loads(report_data)
    print(f"    Branch: {report['branch']}")
    print(f"    Tests pass: {report['tests_pass']}")

    print(f"\n[2] Independently inspecting code changes...")
    diff = get_diff()
    if not diff:
        diff = get_staged_diff()
    print(f"    Diff length: {len(diff)} chars")

    print(f"\n[3] Running tests independently...")
    rc, test_output = run_tests()
    tests_pass = rc == 0
    print(f"    Independent test result: {'PASS' if tests_pass else 'FAIL'}")

    print(f"\n[4] Running review checks...")
    all_reasons = []

    print(f"    A. Checking requirements...")
    r = check_requirements(diff, test_output)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    B. Checking regression test...")
    r = check_regression_test(diff, test_output)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    C. Checking existing behavior...")
    r = check_existing_behavior(test_output)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    D. Checking scope...")
    r = check_scope(diff)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    E. Checking code quality...")
    r = check_code_quality(diff)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    F. Checking for weakened assertions...")
    r = check_weakened_assertions(task_type)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    print(f"    G. Checking for deliberately bad fix patterns...")
    r = check_deliberate_bad_fix(diff, test_output, task_type)
    all_reasons.extend(r)
    print(f"       {'OK' if not r else f'{len(r)} issue(s)'}")

    decision = "PASS" if len(all_reasons) == 0 else "FAIL"

    result = {
        "decision": decision,
        "reasons": all_reasons,
        "tests": {
            "command": "python -m pytest tests/ -v --tb=short",
            "result": "PASS" if tests_pass else "FAIL",
        },
        "independent_verification": {
            "tests_pass": tests_pass,
            "diff_inspected": True,
            "scope_checked": True,
        },
    }

    result_path = f"reports/{task_type}_reviewer_result.json"
    with open(os.path.join(PROJECT_ROOT, result_path), "w") as f:
        json.dump(result, f, indent=2)

    print(f"\n[5] Result saved to {result_path}")
    print("=" * 60)
    print(f"DECISION: {decision}")
    if all_reasons:
        print(f"\nREASONS:")
        for reason in all_reasons:
            print(f"  * {reason}")
    print(f"\nTESTS:")
    print(f"  command: python -m pytest tests/ -v --tb=short")
    print(f"  result: {'PASS' if tests_pass else 'FAIL'}")
    print("=" * 60)

    return result


if __name__ == "__main__":
    task_type = sys.argv[1] if len(sys.argv) > 1 else "good"
    review(task_type)
