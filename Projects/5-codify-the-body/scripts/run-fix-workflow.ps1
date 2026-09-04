# run-fix-workflow.ps1 — Parallel draft-and-review engine (PowerShell)
# Runs all bug-fix candidates in parallel worktrees, then reviews each.
# Parallelism: System.Diagnostics.Process background processes + WaitForExit (wait).
# Note: Start-Process ExitCode is unreliable in PS 5.1 for python.exe, so we use
# System.Diagnostics.Process which returns correct exit codes.
# Usage: .\scripts\run-fix-workflow.ps1

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$ResultsDir = Join-Path $ProjectRoot "results"
$WorktreesDir = Join-Path $ProjectRoot ".worktrees"
$Manifest = Join-Path $ProjectRoot "candidates.json"
$Python = (Get-Command python).Source

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DYNAMIC FIX WORKFLOW - PARALLEL ENGINE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# --- Step 1: Validate prerequisites ---
Write-Host "[STEP 1] Validating prerequisites..."
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "ERROR: python not found" -ForegroundColor Red; exit 1 }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Host "ERROR: git not found" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $Manifest)) { Write-Host "ERROR: candidates.json not found" -ForegroundColor Red; exit 1 }
Set-Location $ProjectRoot
Write-Host "    Prerequisites OK. Python: $Python"

# --- Step 2: Load candidates ---
Write-Host ""
Write-Host "[STEP 2] Loading candidates..."
$CandidateIds = @(python -c "import json; [print(c['id']) for c in json.load(open('candidates.json'))]")
Write-Host "    Loaded $($CandidateIds.Count) candidates: $($CandidateIds -join ', ')"

# --- Step 3: Clean previous state ---
Write-Host ""
Write-Host "[STEP 3] Cleaning previous state..."
git worktree list --porcelain | Select-String "^worktree " | ForEach-Object {
    $wt = ($_ -replace "^worktree ").Trim().Trim('"')
    $wtNorm = $wt.Replace('/','\')
    if ($wtNorm -like "$WorktreesDir*") { git worktree remove --force $wt 2>$null }
}
git worktree prune 2>$null
foreach ($cid in $CandidateIds) {
    $branch = python -c "import json; [print(c['branch']) for c in json.load(open('candidates.json')) if c['id']=='$cid']"
    git branch -D $branch 2>$null
}
if (Test-Path $ResultsDir) { Remove-Item -Recurse -Force $ResultsDir }
New-Item -ItemType Directory -Path $WorktreesDir -Force | Out-Null
New-Item -ItemType Directory -Path $ResultsDir -Force | Out-Null
Write-Host "    Clean."

# --- Capture baseline failures from the clean main tree ---
Write-Host ""
Write-Host "[STEP 3b] Capturing baseline failing tests..."
$baseOut_ = & python -m pytest tests/ -v --tb=no 2>&1
$baseOut = $baseOut_ -join "`n"
$baseline = @()
foreach ($line in ($baseOut -split "`n")) {
    if ($line -match "(?<id>[-\w/\\]+\.py::[\w]+::[\w]+)\s+FAILED") { $baseline += $Matches['id'].Replace('\','/') }
}
$baseline = $baseline | Sort-Object -Unique
$baseline | Set-Content (Join-Path $ResultsDir "baseline_failures.txt")
Write-Host "    Baseline failures captured: $($baseline.Count)"

# --- Step 4: Create worktrees ---
Write-Host ""
Write-Host "[STEP 4] Creating isolated worktrees..."
foreach ($cid in $CandidateIds) {
    $branch = python -c "import json; [print(c['branch']) for c in json.load(open('candidates.json')) if c['id']=='$cid']"
    $worktree = Join-Path $WorktreesDir $cid
    git worktree add --detach $worktree HEAD 2>&1 | Out-Null
    Push-Location $worktree
    git checkout -b $branch 2>$null
    if ($LASTEXITCODE -ne 0) { git checkout $branch 2>$null }
    Pop-Location
    Write-Host "    $cid -> $worktree ($branch)"
}

# --- Helper: run a python process, capture output + exit code ---
function Start-PyProcess {
    param([string]$Script, [string[]]$Arguments, [string]$OutFile, [string]$ErrFile)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Python
    $argList = @("`"$Script`"")
    foreach ($a in $Arguments) { $argList += "`"$a`"" }
    $psi.Arguments = $argList -join " "
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = $ProjectRoot
    $proc = [System.Diagnostics.Process]::Start($psi)
    return $proc
}

function Read-ProcOutput {
    param($Proc, [string]$OutFile, [string]$ErrFile)
    $outText = $Proc.StandardOutput.ReadToEnd()
    $errText = $Proc.StandardError.ReadToEnd()
    if ($OutFile) { Set-Content -Path $OutFile -Value $outText -Encoding ASCII }
    if ($ErrFile) { Set-Content -Path $ErrFile -Value $errText -Encoding ASCII }
}

# --- Step 5 & 6: Run implementers IN PARALLEL ---
Write-Host ""
Write-Host "[STEP 5] Launching implementers in PARALLEL..."
$procList = @()
foreach ($cid in $CandidateIds) {
    $implScript = Join-Path $ScriptDir "implement_candidate.py"
    $outFile = Join-Path $ResultsDir "${cid}_impl_output.txt"
    $errFile = Join-Path $ResultsDir "${cid}_impl_error.txt"
    $p = Start-PyProcess -Script $implScript -Arguments @($cid, $ProjectRoot) -OutFile $outFile -ErrFile $errFile
    $procList += @{ Proc = $p; Id = $cid }
    Write-Host "    Launched $cid (PID: $($p.Id))"
}

Write-Host ""
Write-Host "[STEP 6] Waiting for all implementers..."
foreach ($item in $procList) {
    $item.Proc.WaitForExit()
    Read-ProcOutput -Proc $item.Proc -OutFile (Join-Path $ResultsDir "$($item.Id)_impl_output.txt") -ErrFile (Join-Path $ResultsDir "$($item.Id)_impl_error.txt")
}
$failed = 0
foreach ($item in $procList) {
    $exit = $item.Proc.ExitCode
    if ($exit -eq 0) { Write-Host "    $($item.Id) finished (exit 0)" }
    else { Write-Host "    $($item.Id) finished (exit $exit)" -ForegroundColor Red; $failed++ }
}
Write-Host "    All implementers done. Non-zero exits: $failed"
Write-Host "    (failed implementers are still reviewed - every candidate gets a verdict)"

# --- Step 7: Run reviewers (each inspects its own worktree independently) ---
$baselineFile = Join-Path $ResultsDir "baseline_failures.txt"
Write-Host ""
Write-Host "[STEP 7] Running reviewers..."
$verdicts = @{}
foreach ($cid in $CandidateIds) {
    Write-Host ""
    Write-Host "--- Reviewing $cid ---"
    $outFile = Join-Path $ResultsDir "${cid}_review_output.txt"
    $errFile = Join-Path $ResultsDir "${cid}_review_error.txt"
    $reviewScript = Join-Path $ScriptDir "review_candidate.py"
    $p = Start-PyProcess -Script $reviewScript -Arguments @($cid, $ProjectRoot, $baselineFile) -OutFile $outFile -ErrFile $errFile
    $p.WaitForExit()
    Read-ProcOutput -Proc $p -OutFile $outFile -ErrFile $errFile
    $exitCode = $p.ExitCode
    if ($exitCode -eq 0) {
        $verdicts[$cid] = "PASS"
        Write-Host "    $cid -> PASS (exit $exitCode)" -ForegroundColor Green
    } else {
        $verdicts[$cid] = "FAIL"
        Write-Host "    $cid -> FAIL (exit $exitCode)" -ForegroundColor Red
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

$summary = @{ verdicts = @{}; pass_count = $passCount; fail_count = $failCount }
foreach ($cid in $CandidateIds) { $summary.verdicts[$cid] = $verdicts[$cid] }
$summary | ConvertTo-Json -Depth 3 | Set-Content (Join-Path $ResultsDir "summary.json")

if ($failCount -gt 0) { exit 1 }
exit 0