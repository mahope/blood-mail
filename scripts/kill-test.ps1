# The kill test and the measurements on Windows, with a bench.exe built from scripts/patched-source.sh.
#   scripts\kill-test.ps1 -Bench bench.exe [-Kills 40] [-Messages 0]
# Kills a writing process at random moments, and checks after each kill that the file is sound and that
# every change the program said was saved is there. Then it moves the store away while it is being
# written to, which has to stop the writer. -Messages also measures the speed with that many messages.
param([Parameter(Mandatory)][string]$Bench, [int]$Kills = 40, [int]$Messages = 0)
$ErrorActionPreference = 'Stop'
$Bench = (Resolve-Path $Bench).Path
$dir = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $dir | Out-Null

function Start-Writer([string]$db) {
    $p = Start-Process $Bench -ArgumentList 'write', "`"$db`"" -RedirectStandardOutput "$dir\said.txt" -RedirectStandardError "$dir\err.txt" -PassThru -WindowStyle Hidden
    $null = $p.Handle  # without this, PowerShell forgets the exit code
    $p
}

function Test-Store([string]$db) {
    $ErrorActionPreference = 'Continue'
    $out = & $Bench verify $db "$dir\said.txt" 2>&1
    if ($LASTEXITCODE -ne 0) { throw "the store is not as the writer said: $out" }
    if ("$out" -match '(\d+) confirmed') { [int]$Matches[1] } else { throw "no count in: $out" }
}

try {
    if ($Messages -gt 0) {
        & $Bench fill "$dir\mail.db" $Messages; if ($LASTEXITCODE -ne 0) { throw 'fill failed' }
        & $Bench measure "$dir\mail.db"; if ($LASTEXITCODE -ne 0) { throw 'measure failed' }
    }

    $confirmed = 0
    for ($i = 0; $i -lt $Kills; $i++) {
        $p = Start-Writer "$dir\kill.db"
        Start-Sleep -Milliseconds (Get-Random -Minimum 60 -Maximum 700)
        if ($p.HasExited) { throw "round ${i}: the writer stopped by itself: $(Get-Content "$dir\err.txt" -Raw)" }
        $p.Kill(); $p.WaitForExit()
        $confirmed += Test-Store "$dir\kill.db"
    }
    "$Kills kills, $confirmed confirmed changes checked, none lost"

    $p = Start-Writer "$dir\move.db"
    Start-Sleep -Milliseconds 700
    if ($p.HasExited) { throw "the writer stopped by itself: $(Get-Content "$dir\err.txt" -Raw)" }
    Move-Item "$dir\move.db" "$dir\moved.db"
    if (-not $p.WaitForExit(5000)) { $p.Kill(); $p.WaitForExit(); throw 'the writer went on after its store was moved away' }
    if ($p.ExitCode -eq 0) { throw 'the writer said that all was well after its store was moved away' }
    if (Test-Path "$dir\move.db-wal") { Move-Item "$dir\move.db-wal" "$dir\moved.db-wal" }
    "moved while writing: the writer stopped, and $(Test-Store "$dir\moved.db") confirmed changes are there"
} finally {
    Remove-Item -Recurse -Force $dir
}
