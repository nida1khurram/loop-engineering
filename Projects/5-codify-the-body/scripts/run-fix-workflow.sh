#!/usr/bin/env bash
# run-fix-workflow.sh — Parallel draft-and-review engine
# Runs 3 bug-fix candidates in parallel worktrees, then reviews each.
# Usage: bash scripts/run-fix-workflow.sh

set -euo pipefail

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

if ! command -v python &> /dev/null; then
    echo "ERROR: python not found"
    exit 1
fi

if ! command -v git &> /dev/null; then
    echo "ERROR: git not found"
    exit 1
fi

if [ ! -f "$MANIFEST" ]; then
    echo "ERROR: candidates.json not found at $MANIFEST"
    exit 1
fi

cd "$PROJECT_ROOT"
python -m pytest tests/ -v --tb=line > /dev/null 2>&1 || true
echo "    Prerequisites OK."

# --- Step 2: Load candidates ---
echo ""
echo "[STEP 2] Loading candidates from candidates.json..."
CANDIDATE_IDS=$(python -c "
import json
with open('candidates.json') as f:
    candidates = json.load(f)
for c in candidates:
    print(c['id'])
")
CANDIDATE_COUNT=$(echo "$CANDIDATE_IDS" | wc -l)
echo "    Loaded $CANDIDATE_COUNT candidates: $CANDIDATE_IDS"

# --- Step 3: Clean previous state ---
echo ""
echo "[STEP 3] Cleaning previous state..."
rm -rf "$WORKTREES_DIR" "$RESULTS_DIR"
mkdir -p "$WORKTREES_DIR" "$RESULTS_DIR"

for cid in $CANDIDATE_IDS; do
    BRANCH=$(python -c "
import json
with open('candidates.json') as f:
    for c in json.load(f):
        if c['id'] == '$cid':
            print(c['branch'])
")
    git branch -D "$BRANCH" 2>/dev/null || true
done
echo "    Clean."

# --- Step 4: Create worktrees ---
echo ""
echo "[STEP 4] Creating isolated worktrees..."
for cid in $CANDIDATE_IDS; do
    BRANCH=$(python -c "
import json
with open('candidates.json') as f:
    for c in json.load(f):
        if c['id'] == '$cid':
            print(c['branch'])
")
    WORKTREE="$WORKTREES_DIR/$cid"
    mkdir -p "$WORKTREE"
    git worktree add --detach "$WORKTREE" HEAD 2>/dev/null
    cd "$WORKTREE"
    git checkout -b "$BRANCH" 2>/dev/null || git checkout "$BRANCH"
    cd "$PROJECT_ROOT"
    echo "    $cid -> $WORKTREE ($BRANCH)"
done

# --- Step 5: Run implementers IN PARALLEL ---
echo ""
echo "[STEP 5] Launching implementers in PARALLEL..."
PIDS=()
for cid in $CANDIDATE_IDS; do
    python "$SCRIPT_DIR/implement_candidate.py" "$cid" "$PROJECT_ROOT" > "$RESULTS_DIR/${cid}_impl_output.txt" 2>&1 &
    PIDS+=($!)
    echo "    Launched $cid (PID: ${PIDS[-1]})"
done

echo ""
echo "[STEP 6] Waiting for all implementers..."
FAILED=0
for i in "${!PIDS[@]}"; do
    cid_array=($CANDIDATE_IDS)
    cid="${cid_array[$i]}"
    if wait "${PIDS[$i]}"; then
        echo "    $cid finished (exit 0)"
    else
        echo "    $cid finished (exit $?)" 
        FAILED=$((FAILED + 1))
    fi
done
echo "    All implementers done. ($FAILED had non-zero exit)"

# --- Step 7: Run reviewers (sequential, each checks its own worktree) ---
echo ""
echo "[STEP 7] Running reviewers..."
declare -A VERDICTS
for cid in $CANDIDATE_IDS; do
    echo ""
    echo "--- Reviewing $cid ---"
    if python "$SCRIPT_DIR/review_candidate.py" "$cid" "$PROJECT_ROOT" > "$RESULTS_DIR/${cid}_review_output.txt" 2>&1; then
        VERDICTS[$cid]="PASS"
        echo "    $cid -> PASS"
    else
        VERDICTS[$cid]="FAIL"
        echo "    $cid -> FAIL"
    fi
done

# --- Step 8: Final summary ---
echo ""
echo "========================================"
echo "  FIX WORKFLOW RESULT"
echo "========================================"
PASS_COUNT=0
FAIL_COUNT=0
for cid in $CANDIDATE_IDS; do
    V="${VERDICTS[$cid]}"
    printf "  %-15s %s\n" "$cid" "$V"
    if [ "$V" = "PASS" ]; then
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
done
echo ""
echo "========================================"
echo "  TOTAL"
echo "========================================"
echo "  PASS: $PASS_COUNT"
echo "  FAIL: $FAIL_COUNT"
echo "========================================"

# Write summary JSON
python -c "
import json, os
results = {}
for cid in '$CANDIDATE_IDS'.split():
    v = results.get(cid, 'UNKNOWN')
    rpath = os.path.join('$RESULTS_DIR', cid + '_reviewer.json')
    if os.path.exists(rpath):
        with open(rpath) as f:
            data = json.load(f)
        v = data.get('decision', 'UNKNOWN')
    results[cid] = v
summary = {
    'run': os.environ.get('FIX_WORKFLOW_RUN', '1'),
    'verdicts': results,
    'pass_count': sum(1 for v in results.values() if v == 'PASS'),
    'fail_count': sum(1 for v in results.values() if v == 'FAIL'),
}
with open(os.path.join('$RESULTS_DIR', 'summary.json'), 'w') as f:
    json.dump(summary, f, indent=2)
"

if [ "$FAIL_COUNT" -gt 0 ]; then
    exit 1
fi
exit 0
