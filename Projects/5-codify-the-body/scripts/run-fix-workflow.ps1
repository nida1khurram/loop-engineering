# run-fix-workflow.ps1 — Parallel draft-and-review engine (PowerShell)
# Runs 3 bug-fix candidates in parallel, then reviews each.
# Usage: .\scripts\run-fix-workflow.ps1

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$ResultsDir = Join-Path $ProjectRoot "results"
$WorktreesDir = Join-Path $ProjectRoot ".worktrees"
$Manifest = Join-Path $ProjectRoot "candidates.json"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DYNAMIC FIX WORKFLOW - PARALLEL ENGINE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# --- Step 1: Validate prerequisites ---
Write-Host "[STEP 1] Validating prerequisites..."
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: python not found" -ForegroundColor Red; exit 1
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: git not found" -ForegroundColor Red; exit 1
}
if (-not (Test-Path $Manifest)) {
    Write-Host "ERROR: candidates.json not found" -ForegroundColor Red; exit 1
}
Set-Location $ProjectRoot
Write-Host "    Prerequisites OK."

# --- Step 2: Load candidates ---
Write-Host ""
Write-Host "[STEP 2] Loading candidates..."
$CandidateIds = python -c "import json; [print(c['id']) for c in json.load(open('candidates.json'))]"
Write-Host "    Loaded candidates: $($CandidateIds -join ', ')"

# --- Step 3: Clean previous state ---
Write-Host ""
Write-Host "[STEP 3] Cleaning previous state..."
if (Test-Path $WorktreesDir) { Remove-Item -Recurse -Force $WorktreesDir }
if (Test-Path $ResultsDir) { Remove-Item -Recurse -Force $ResultsDir }
New-Item -ItemType Directory -Path $WorktreesDir -Force | Out-Null
New-Item -ItemType Directory -Path $ResultsDir -Force | Out-Null

foreach ($cid in $CandidateIds) {
    $branch = python -c "import json; [print(c['branch']) for c in json.load(open('candidates.json')) if c['id']=='$cid']"
    git branch -D $branch 2>$null
}
Write-Host "    Clean."

# --- Step 4: Create worktrees ---
Write-Host ""
Write-Host "[STEP 4] Creating isolated worktrees..."
foreach ($cid in $CandidateIds) {
    $branch = python -c "import json; [print(c['branch']) for c in json.load(open('candidates.json')) if c['id']=='$cid']"
    $worktree = Join-Path $WorktreesDir $cid
    New-Item -ItemType Directory -Path $worktree -Force | Out-Null
    git worktree add --detach $worktree HEAD 2>$null
    Push-Location $worktree
    git checkout -b $branch 2>$null
    Pop-Location
    Write-Host "    $cid -> $worktree ($branch)"
}

# --- Step 5 & 6: Run implementers IN PARALLEL ---
Write-Host ""
Write-Host "[STEP 5] Launching implementers in PARALLEL..."
$jobs = @()
foreach ($cid in $CandidateIds) {
    $outputFile = Join-Path $ResultsDir "${cid}_impl_output.txt"
    $job = Start-Job -ScriptBlock {
        param($pyScript, $cid, $projRoot, $outFile)
        Set-Location $projRoot
        python $pyScript $cid $projRoot > $outFile 2>&1
        exit $LASTEXITCODE
    } -ArgumentList (Join-Path $ScriptDir "implement_candidate.py"), $cid, $ProjectRoot, $outputFile
    $jobs += @{ Job = $job; Id = $cid }
    Write-Host "    Launched $cid (Job Id: $($job.Id))"
}

Write-Host ""
Write-Host "[STEP 6] Waiting for all implementers..."
$results = $jobs | ForEach-Object {
    $r = Receive-Job -Job $_.Job -Wait -Force
    $exitCode = $_.Job.ChildJobs[0].JobStateInfo.ExitCode
    $status = if ($exitCode -eq 0) { "OK" } else { "exit $exitCode" }
    Write-Host "    $($_.Id) finished ($status)"
    @{ Id = $_.Id; ExitCode = $exitCode }
}
Remove-Job -Job ($jobs | ForEach-Object { $_.Job }) -Force 2>$null
Write-Host "    All implementers done."

# --- Step 7: Run reviewers ---
Write-Host ""
Write-Host "[STEP 7] Running reviewers..."
$verdicts = @{}
foreach ($cid in $CandidateIds) {
    Write-Host ""
    Write-Host "--- Reviewing $cid ---"
    $outputFile = Join-Path $ResultsDir "${cid}_review_output.txt"
    Push-Location $ProjectRoot
    python (Join-Path $ScriptDir "review_candidate.py") $cid $ProjectRoot *> $outputFile
    $exitCode = $LASTEXITCODE
    Pop-Location
    if ($exitCode -eq 0) {
        $verdicts[$cid] = "PASS"
        Write-Host "    $cid -> PASS" -ForegroundColor Green
    } else {
        $verdicts[$cid] = "FAIL"
        Write-Host "    $cid -> FAIL" -ForegroundColor Red
    }
}

# --- Step 8: Final summary ---
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIX WORKFLOW RESULT" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
$passCount = 0; $failCount = 0
foreach ($cid in $CandidateIds) {
    $v = $verdicts[$cid]
    $color = if ($v -eq "PASS") { "Green" } else { "Red" }
    Write-Host ("  {0,-15} {1}" -f $cid, $v) -ForegroundColor $color
    if ($v -eq "PASS") { $passCount++ } else { $failCount++ }
}
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  TOTAL" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PASS: $passCount" -ForegroundColor Green
Write-Host "  FAIL: $failCount" -ForegroundColor $(if ($failCount -gt 0) { "Red" } else { "Green" })
Write-Host "========================================" -ForegroundColor Cyan

# Write summary JSON
$summary = @{ verdicts = @{}; pass_count = $passCount; fail_count = $failCount }
foreach ($cid in $CandidateIds) {
    $summary.verdicts[$cid] = $verdicts[$cid]
}
$summary | ConvertTo-Json -Depth 3 | Set-Content (Join-Path $ResultsDir "summary.json")

if ($failCount -gt 0) { exit 1 }
exit 0
