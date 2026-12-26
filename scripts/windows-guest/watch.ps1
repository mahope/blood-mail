# Started by Watch in common.ps1. Ends the script $who when it has run for so many minutes, and turns the machine off.
param([int]$who, [int]$minutes, [string]$log, [string]$copy)
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { exit 1 }
$end = (Get-Date).AddMinutes($minutes)
while ((Get-Date) -lt $end) {
  if (-not (Get-Process -Id $who -ErrorAction SilentlyContinue)) { exit }
  Start-Sleep 5
}
Stop-Process -Id $who -Force -ErrorAction SilentlyContinue
Get-Process mail, mail-app -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
[IO.File]::AppendAllText($log, "$(Get-Date -Format HH:mm:ss) RESULT UNDECIDED the rest of this part: it was not done after $minutes minutes, and was ended. The line above was the last`r`n")
Copy-Item $log $copy -Force
Start-Sleep 3
Stop-Computer -Force
