#!/usr/bin/env bash
# run-fix-workflow.sh — Parallel draft-and-review engine
# Runs all bug-fix candidates in parallel worktrees, then reviews each.
# Parallelism: & (background jobs) + wait.
# Usage: bash scripts/run-fix-workflow.sh

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
RESULTS_DIR="$PROJECT_ROOT/results"
WORKTREES_DIR="$PROJECT_ROOT/.worktrees"
MANIFEST="$PROJECT_ROOT/candidates.json"

echo "========================================"
echo "  DYNAMIC FIX WORKFLOW — PARALLEL ENGINE"
echo "========================================"
echo ""

# --- Step 1: Validate prerequisites ---
echo "[STEP 1] Validating prerequisites..."
if ! command -v python >/dev/null 2>&1; then echo "ERROR: python not found"; exit 1; fi
if ! command -v git >/dev/null 2>&1; then echo "ERROR: git not found"; exit 1; fi
if [ ! -f "$MANIFEST" ]; then echo "ERROR: candidates.json not found at $MANIFEST"; exit 1; fi
cd "$PROJECT_ROOT" || exit 1
echo "    Prerequisites OK."

# --- Step 2: Load candidates ---
echo ""
echo "[STEP 2] Loading candidates from candidates.json..."
CANDIDATE_IDS=$(python -c "
import json
for c in json.load(open('candidates.json')):
    print(c['id'])
")
CANDIDATE_COUNT=$(echo "$CANDIDATE_IDS" | wc -l)
echo "    Loaded $CANDIDATE_COUNT candidates:"
echo "    $CANDIDATE_IDS" | sed 's/^/      /'

# --- Step 3: Clean previous state ---
echo ""
echo "[STEP 3] Cleaning previous state..."
# Remove worktrees belonging to this project first so branches can be deleted
git worktree list --porcelain | awk '/^worktree /{print $2}' | while read -r wt; do
    wt_norm=$(echo "$wt" | sed 's|/|\\|g')
    wt_base=$(echo "$WORKTREES_DIR" | sed 's|/|\\|g')
    case "$wt_norm" in
        "$wt_base"*) git worktree remove --force "$wt" 2>/dev/null || true ;;
    esac
done
git worktree prune 2>/dev/null || true
for cid in $CANDIDATE_IDS; do
    BRANCH=$(python -c "
import json
for c in json.load(open('candidates.json')):
    if c['id'] == '$cid':
        print(c['branch'])
")
    git branch -D "$BRANCH" 2>/dev/null || true
done
rm -rf "$WORKTREES_DIR" "$RESULTS_DIR"
mkdir -p "$WORKTREES_DIR" "$RESULTS_DIR"
echo "    Clean."

# --- Capture baseline failures (tests already broken before any candidate work) ---
echo ""
echo "[STEP 3b] Capturing baseline failing tests..."
python -m pytest tests/ -v --tb=no > "$RESULTS_DIR/_baseline_run.txt" 2>&1 || true
python - "$RESULTS_DIR/baseline_failures.txt" "$RESULTS_DIR/_baseline_run.txt" <<'PYEOF'
import re, sys
baseline_path, run_path = sys.argv[1], sys.argv[2]
ids = set()
with open(run_path) as f:
    for line in f:
        if "FAILED" in line:
            for m in re.findall(r"([-\w/\\]+\.py::[\w]+::[\w]+)", line):
                nid = m.replace("\\", "/")
                ids.add(nid)
with open(baseline_path, "w") as f:
    for nid in sorted(ids):
        f.write(nid + "\n")
print(f"    Baseline failures captured: {len(ids)}")
PYEOF

# --- Step 4: Create worktrees ---
echo ""
echo "[STEP 4] Creating isolated worktrees..."
for cid in $CANDIDATE_IDS; do
    BRANCH=$(python -c "
import json
for c in json.load(open('candidates.json')):
    if c['id'] == '$cid':
        print(c['branch'])
")
    WORKTREE="$WORKTREES_DIR/$cid"
    git worktree add --detach "$WORKTREE" HEAD >/dev/null 2>&1
    (cd "$WORKTREE" && git checkout -b "$BRANCH" >/dev/null 2>&1 || git checkout "$BRANCH" >/dev/null 2>&1)
    echo "    $cid -> $WORKTREE ($BRANCH)"
done

# --- Step 5: Run implementers IN PARALLEL (&) ---
echo ""
echo "[STEP 5] Launching implementers in PARALLEL..."
PIDS=()
for cid in $CANDIDATE_IDS; do
    python "$SCRIPT_DIR/implement_candidate.py" "$cid" "$PROJECT_ROOT" \
        > "$RESULTS_DIR/${cid}_impl_output.txt" 2>&1 &
    PIDS+=("$!")
    echo "    Launched $cid (PID: ${PIDS[-1]})"
done

# --- Step 6: Wait for all implementers ---
echo ""
echo "[STEP 6] Waiting for all implementers..."
idx=0
CID_ARRAY=($CANDIDATE_IDS)
for pid in "${PIDS[@]}"; do
    cid="${CID_ARRAY[$idx]}"
    if wait "$pid"; then
        echo "    $cid finished (exit 0)"
    else
        echo "    $cid finished (exit $?)"
    fi
    idx=$((idx + 1))
done
echo "    All implementers done."

# --- Step 7: Run reviewers (sequential, each checks its own worktree) ---
echo ""
echo "[STEP 7] Running reviewers..."
declare -A VERDICTS
for cid in $CANDIDATE_IDS; do
    echo ""
    echo "--- Reviewing $cid ---"
    if python "$SCRIPT_DIR/review_candidate.py" "$cid" "$PROJECT_ROOT" "$RESULTS_DIR/baseline_failures.txt" \
        > "$RESULTS_DIR/${cid}_review_output.txt" 2>&1; then
        VERDICTS["$cid"]="PASS"
        echo "    $cid -> PASS"
    else
        VERDICTS["$cid"]="FAIL"
        echo "    $cid -> FAIL"
    fi
done

# --- Step 8: Final summary ---
PASS_COUNT=0
FAIL_COUNT=0
echo ""
echo "========================================"
echo "  FIX WORKFLOW RESULT"
echo "========================================"
for cid in $CANDIDATE_IDS; do
    V="${VERDICTS[$cid]:-UNKNOWN}"
    printf "  %-15s %s\n" "$cid" "$V"
    if [ "$V" = "PASS" ]; then PASS_COUNT=$((PASS_COUNT + 1)); else FAIL_COUNT=$((FAIL_COUNT + 1)); fi
done
echo ""
echo "========================================"
echo "  TOTAL"
echo "========================================"
echo "  PASS: $PASS_COUNT"
echo "  FAIL: $FAIL_COUNT"
echo "========================================"

# Write summary.json
CANDIDATE_IDS_OUT="$CANDIDATE_IDS" RESULTS_DIR_OUT="$RESULTS_DIR" python -c "
import json, os
ids = os.environ['CANDIDATE_IDS_OUT'].split()
result_dir = os.environ['RESULTS_DIR_OUT']
verdicts = {}
for cid in ids:
    rpath = os.path.join(result_dir, cid + '_reviewer.json')
    if os.path.exists(rpath):
        with open(rpath) as f:
            verdicts[cid] = json.load(f).get('decision', 'UNKNOWN')
    else:
        verdicts[cid] = 'UNKNOWN'
summary = {
    'verdicts': verdicts,
    'pass_count': sum(1 for v in verdicts.values() if v == 'PASS'),
    'fail_count': sum(1 for v in verdicts.values() if v == 'FAIL'),
}
with open(os.path.join(result_dir, 'summary.json'), 'w') as f:
    json.dump(summary, f, indent=2)
"

if [ "$FAIL_COUNT" -gt 0 ]; then exit 1; fi
exit 0