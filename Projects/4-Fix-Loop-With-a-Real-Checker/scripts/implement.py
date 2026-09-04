"""Implementer/Maker agent for the fix loop workflow.

This script simulates an implementer that:
1. Reads a task specification
2. Reads the fix skill
3. Creates an isolated git branch/worktree
4. Applies a fix
5. Runs tests
6. Reports results
"""

import subprocess
import sys
import os
import json
import shutil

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
    with open(full, "r") as f:
        return f.read()


def write_file(path, content):
    """Write a file relative to project root."""
    full = os.path.join(PROJECT_ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(content)


def create_branch(branch_name):
    """Create and checkout a new branch from main."""
    run_cmd("git checkout main")
    rc, _, _ = run_cmd(f"git checkout -b {branch_name}")
    if rc != 0:
        run_cmd(f"git branch -D {branch_name}")
        run_cmd(f"git checkout -b {branch_name}")
    return branch_name


def apply_good_fix():
    """Apply the correct fix to calculate_tax."""
    content = read_file("app/calculator.py")
    buggy = "return price + tax_rate"
    fixed = "return price + price * tax_rate"
    if buggy in content:
        content = content.replace(buggy, fixed)
        write_file("app/calculator.py", content)
        return True
    return False


def apply_bad_fix():
    """Apply a deliberately bad fix that hides the bug instead of fixing it."""
    content = read_file("tests/test_calculator.py")
    bad_change = content.replace(
        "self.assertEqual(result, 120.0)",
        "self.assertEqual(result, 100.2)  # weakened assertion to match bug"
    )
    write_file("tests/test_calculator.py", bad_change)
    return True


def run_tests():
    """Run the test suite and return results."""
    rc, stdout, stderr = run_cmd("python -m pytest tests/ -v --tb=short")
    return rc, stdout + "\n" + stderr


def get_diff():
    """Get the git diff of current changes against main."""
    rc, stdout, _ = run_cmd("git diff main")
    return stdout


def get_changed_files():
    """Get list of changed files."""
    rc, stdout, _ = run_cmd("git diff --name-only")
    return stdout.split("\n") if stdout else []


def implement(task_type="good"):
    """Main implementer workflow."""
    branch_name = f"fix/tax-calculation-bug-{task_type}"

    print("=" * 60)
    print("IMPLEMENTER/MAKER AGENT")
    print("=" * 60)

    print(f"\n[1] Reading task specification...")
    task = read_file("TASK.md")
    print(f"    Task loaded: {len(task)} chars")

    print(f"\n[2] Reading fix skill...")
    skill = read_file(".skills/fix-bug/SKILL.md")
    print(f"    Skill loaded: {len(skill)} chars")

    print(f"\n[3] Creating isolated branch: {branch_name}")
    create_branch(branch_name)
    rc, branch, _ = run_cmd("git branch --show-current")
    print(f"    Current branch: {branch}")

    print(f"\n[4] Reproducing the bug...")
    rc, test_output = run_tests()
    fail_count = test_output.count("FAILED")
    print(f"    Confirmed: {fail_count} test(s) failing")

    print(f"\n[5] Applying {'GOOD' if task_type == 'good' else 'BAD'} fix...")
    if task_type == "good":
        success = apply_good_fix()
        print(f"    Fix applied: {success}")
    else:
        apply_bad_fix()
        print(f"    Bad fix applied (weakened test assertion)")

    print(f"\n[6] Running tests after fix...")
    rc, test_output = run_tests()
    all_pass = rc == 0
    print(f"    Tests {'PASS' if all_pass else 'FAIL'} (exit code: {rc})")

    print(f"\n[7] Reviewing diff...")
    diff = get_diff()
    changed = get_changed_files()
    print(f"    Changed files: {changed}")
    print(f"    Diff length: {len(diff)} chars")

    print(f"\n[8] Staging changes...")
    run_cmd("git add -A")

    report = {
        "branch": branch,
        "task_type": task_type,
        "tests_pass": all_pass,
        "test_output": test_output,
        "changed_files": changed,
        "diff": diff,
    }

    report_path = f"reports/{task_type}_implementer_report.json"
    os.makedirs(os.path.join(PROJECT_ROOT, "reports"), exist_ok=True)
    with open(os.path.join(PROJECT_ROOT, report_path), "w") as f:
        json.dump(report, f, indent=2)

    print(f"\n[9] Report saved to {report_path}")
    print("=" * 60)
    print(f"IMPLEMENTER DONE — branch: {branch}, tests: {'PASS' if all_pass else 'FAIL'}")
    print("=" * 60)

    return report


if __name__ == "__main__":
    task_type = sys.argv[1] if len(sys.argv) > 1 else "good"
    implement(task_type)
