"""Implementer agent for a single candidate in the parallel fix workflow.

Reads a candidate definition, works inside an isolated worktree,
applies the fix, runs tests, and writes an implementation report.

Usage:
    python scripts/implement_candidate.py <candidate_id> <project_root>
"""

import subprocess
import sys
import os
import json
import shutil


def run_cmd(cmd, cwd):
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True, cwd=cwd
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def main():
    if len(sys.argv) < 3:
        print("Usage: implement_candidate.py <candidate_id> <project_root>")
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
        print(f"ERROR: candidate {candidate_id} not found in manifest")
        sys.exit(1)

    worktree_path = os.path.join(project_root, candidate["worktree"])
    branch = candidate["branch"]
    fix = candidate["apply_fix"]
    fix_type = candidate["fix_type"]

    print(f"=" * 60)
    print(f"IMPLEMENTER: {candidate_id} ({fix_type} fix)")
    print(f"=" * 60)
    print(f"  Worktree: {worktree_path}")
    print(f"  Branch:   {branch}")

    if not os.path.isdir(worktree_path):
        print(f"ERROR: Worktree does not exist: {worktree_path}")
        sys.exit(1)

    print(f"\n[1] Reproducing the bug...")
    rc, stdout, stderr = run_cmd("python -m pytest tests/ -v --tb=line", worktree_path)
    fail_count = stdout.count("FAILED")
    print(f"    Confirmed: {fail_count} test(s) failing")

    print(f"\n[2] Applying {'GOOD' if fix_type == 'good' else 'BAD'} fix...")
    fix_file = os.path.join(worktree_path, fix["file"])
    with open(fix_file, "r") as f:
        content = f.read()

    if fix["old"] not in content:
        print(f"    WARNING: expected string not found in {fix['file']}")
        print(f"    Looking for: {fix['old'][:80]}...")
        sys.exit(1)

    content = content.replace(fix["old"], fix["new"], 1)
    with open(fix_file, "w") as f:
        f.write(content)
    print(f"    Fix applied to {fix['file']}")

    print(f"\n[3] Running tests after fix...")
    rc, stdout, stderr = run_cmd("python -m pytest tests/ -v --tb=short", worktree_path)
    tests_pass = rc == 0
    print(f"    Tests: {'PASS' if tests_pass else 'FAIL'} (exit code: {rc})")

    print(f"\n[4] Reviewing diff...")
    rc, diff, _ = run_cmd("git diff", worktree_path)
    rc2, staged_diff, _ = run_cmd("git diff --cached", worktree_path)
    full_diff = diff + "\n" + staged_diff if staged_diff else diff
    print(f"    Diff length: {len(full_diff)} chars")

    run_cmd("git add -A", worktree_path)

    report = {
        "candidate_id": candidate_id,
        "fix_type": fix_type,
        "branch": branch,
        "worktree": candidate["worktree"],
        "tests_pass": tests_pass,
        "test_output": stdout,
        "diff": full_diff,
    }

    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    report_path = os.path.join(results_dir, f"{candidate_id}_implementer.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    print(f"\n[5] Report saved to results/{candidate_id}_implementer.json")
    print(f"=" * 60)
    print(f"IMPLEMENTER DONE: {candidate_id} -- tests: {'PASS' if tests_pass else 'FAIL'}")
    print(f"=" * 60)


if __name__ == "__main__":
    main()
