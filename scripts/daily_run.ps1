# Daily resume of the main experiment under the Gemini free-tier quota (500 requests/day).
# Registered as the Windows scheduled task "MacroBlind-BIST daily run" (11:05 every day,
# after the quota reset at midnight Pacific). Safe to run by hand: finished jobs come from
# the cache, and the run stops cleanly when the daily quota is used up.
# Log: results/runs/daily_run.log

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$log = Join-Path $root "results\runs\daily_run.log"
$py = Join-Path $root ".venv\Scripts\python.exe"

"===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') start =====" | Out-File $log -Append -Encoding utf8
& $py -m macroblind run --model flash-lite --scenarios S1,S2,S3,S4,S5,S6,S7,P0 --reps 5 --yes *>&1 |
    Out-File $log -Append -Encoding utf8
"----- report -----" | Out-File $log -Append -Encoding utf8
& $py -m macroblind report *>&1 | Out-File $log -Append -Encoding utf8
"===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') end =====" | Out-File $log -Append -Encoding utf8
