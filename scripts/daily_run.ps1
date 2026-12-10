# Daily resume of the experiment under the Gemini free-tier quota (500 requests/day/model).
# Registered as the Windows scheduled task "MacroBlind-BIST daily run" (11:15 every day,
# after the quota reset at midnight Pacific). Safe to run by hand: finished jobs come from
# the cache, and each run stops cleanly when its daily quota is used up.
# After the runs it rebuilds the report, the balanced preliminary analysis and the LinkedIn
# PDF, then commits and pushes results to GitHub.
# Log: results/runs/daily_run.log

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$log = Join-Path $root "results\runs\daily_run.log"
$py = Join-Path $root ".venv\Scripts\python.exe"
$git = "C:\Program Files\Git\cmd\git.exe"
$scen = "S1,S2,S3,S4,S5,S6,S7,P0"

function Write-Log($msg) { $msg | Out-File $log -Append -Encoding utf8 }

Write-Log "===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') start ====="
# Main model (5 reps, explicit + implicit) and second model (1 rep, explicit + implicit) use
# separate daily quotas, so they run at the same time.
$log2 = Join-Path $root "results\runs\daily_run_second_model.log"
$second = Start-Process -FilePath $py -ArgumentList "-m macroblind run --model flash-lite-31 --scenarios $scen --reps 1 --conditions explicit,implicit --yes" -WorkingDirectory $root -RedirectStandardOutput $log2 -NoNewWindow -PassThru
# Several passes: jobs skipped after repeated 503 "high demand" errors are retried by the
# next pass; once the daily quota is used up each pass stops at once.
foreach ($pass in 1..4) {
    Write-Log "----- main model pass $pass -----"
    & $py -m macroblind run --model flash-lite --scenarios $scen --reps 5 --yes *>&1 | Out-File $log -Append -Encoding utf8
}
$second.WaitForExit()
Write-Log "----- report + analysis + PDF -----"
& $py -m macroblind report *>&1 | Out-File $log -Append -Encoding utf8
& $py scripts\preliminary_analysis.py *>&1 | Out-File $log -Append -Encoding utf8
& $py scripts\linkedin_carousel.py *>&1 | Out-File $log -Append -Encoding utf8
Write-Log "----- git push -----"
& $git add results paper *>&1 | Out-File $log -Append -Encoding utf8
$msgFile = Join-Path $env:TEMP "macroblind_commit_msg.txt"
[IO.File]::WriteAllText($msgFile, "Daily update: experiment progress and refreshed results ($(Get-Date -Format 'yyyy-MM-dd'))`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`n", (New-Object Text.UTF8Encoding($false)))
& $git commit -q -F $msgFile *>&1 | Out-File $log -Append -Encoding utf8
& $git push -q *>&1 | Out-File $log -Append -Encoding utf8
Write-Log "===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') end ====="
