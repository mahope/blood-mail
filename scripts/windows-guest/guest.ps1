# Runs ONLY inside the disposable machine (computer name DISPOSABLE), as the ordinary user, with invented mail and no network. Or in the
# rehearsal on Linux, with programs that only look like ours. See run.sh and rehearse.sh.
# Goes through the cases of cases.txt for this machine. Each runs in a process of its own with a time of its own, and what is reached is on
# the disk before it begins. So a machine that stood still can be started again, and goes on with the case after it. See STOPS.md about what goes on.
param([string]$Case = '')
$ErrorActionPreference = 'Continue'; $ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'DISPOSABLE' -and -not ($env:OS -ne 'Windows_NT' -and $env:GUEST_REHEARSAL -eq 'yes')) { Write-Host 'Wrong machine, stopping.'; exit 1 }
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = if ($env:OS -eq 'Windows_NT') { "$env:USERPROFILE\bm15" } else { $env:GUEST_HOME }
if (-not (Test-Path $w)) { [void](New-Item -ItemType Directory $w) }
$script:case = $Case; $script:only = $Case -eq 'owners'; $script:stopped = $false; $script:shared = $false
foreach ($x in 'common', 'update', 'kill', 'odd', 'large') { . ([IO.Path]::Combine($src, "$x.ps1")) }

# The old programs need the runtime of Visual C++, which this Windows does not have. It is found by the path, so no folder of a program gets
# a file more. The case `runtime` is without it. A case is a process of its own that gets the path of this one, with the folder already in it. So it
# is taken out here, and not only left out.
$sep = "$([IO.Path]::PathSeparator)"; $folder = J $src 'vc'
$script:plain = @($env:PATH -split $sep | Where-Object { $_ -and $_.TrimEnd('\', '/') -ne $folder }) -join $sep
$env:PATH = "$folder$sep$script:plain"

if ($Case) {
  $part = $Case -split '-'; $name = $part[0]; $rest = @($part | Select-Object -Skip 1)
  try { & "Case-$name" @rest; Points; EndAll; Log "ENDED $Case" }
  catch { Points; EndAll; if ($script:stopped) { Log "STOPPED $Case at its first fault" } else { Log "BROKEN $Case $(Fault $_)" } }
  exit
}

# Another PowerShell with a script of this folder. What it writes besides its lines, as a fault that nobody caught, is read here and shown to nobody.
$drains = New-Object Collections.ArrayList
function Script($file, $list) {
  $i = New-Object Diagnostics.ProcessStartInfo $(if ($win) { "$env:windir\System32\WindowsPowerShell\v1.0\powershell.exe" } else { (Get-Process -Id $PID).Path })
  $i.Arguments = "-NoProfile $(if ($win) { '-ExecutionPolicy Bypass ' })-File `"$(J $src $file)`" $list"; $i.UseShellExecute = $false; $i.CreateNoWindow = $true
  $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true
  $x = [Diagnostics.Process]::Start($i); foreach ($y in $x.StandardOutput, $x.StandardError) { [void]$drains.Add($y.ReadToEndAsync()) }; return $x
}
[void](Script 'beat.ps1' $PID)
# What a case with a fault has left on the small disk is moved to the large one with its name, so that it can still be looked at and the next case has an empty
# disk. A copy that is not whole is a fault of the trial. Of a case that held nothing is there, and `Fresh` sees that.
function Rescue($name) {
  $top = Drive 'SMALL'; EndAll; FreeRoom $top; $from = J $top 'data'; if (-not (Test-Path $from)) { return }
  $to = J (Drive 'OUT') "left-$name"; [void](New-Item -ItemType Directory $to -Force); $n = 0
  foreach ($x in @(Get-ChildItem $from -Recurse -File -Force)) { $as = J $to "$n-$($x.Name)"; [IO.File]::Copy($x.FullName, $as, $true); if ((Hash $as) -ne (Hash $x.FullName)) { throw 'what a case left could not be copied' }; $n++ }
  Log "SEEN $n files that $name left on the small disk are moved to the disk OUT:`n$((Get-ChildItem $from -Force | Sort-Object Name | ForEach-Object { "$($_.Name)=$(if ($_.PSIsContainer) { 'folder' } else { $_.Length })" }) -join "`n")"
  Gone $from
}
$machine = (Text (J $src 'what.txt')).Trim()
$all = @((Text (J $src 'cases.txt')) -split "`r?`n" | Where-Object { $_ -match '^[ABC]\s' } | ForEach-Object { $p = $_.Trim() -split '\s+'; @{ machine = $p[0]; name = $p[1]; minutes = [int]$p[2]; flags = $p[3] -split ',' } } | Where-Object { $_.machine -eq $machine })
$looks = @($all | Where-Object { $_.flags -contains 'look' }); $all = @($all | Where-Object { $_.flags -notcontains 'look' })
# When all of them were over before this start, it is the one for what is only looked at. See run.sh.
$again = $all.Count -gt 0 -and @($all | Where-Object { (Peek (J $w "turn-$($_.name)")).Trim() -ne '9' }).Count -eq 0
try {
  if ($win) {
    $net = @(Get-NetAdapter -ErrorAction SilentlyContinue).Count; Log "SEEN machine $machine, network adapters: $net, $env:PROCESSOR_ARCHITECTURE, started $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('HH:mm:ss'))`n$((Get-CimInstance Win32_OperatingSystem).Caption)"
    if ($net -ne 0) { Shared 'there is a network in this machine, so nothing is tried' }
  }
  if ($env:GUEST_NET -and -not $win) { Shared 'there is a network in this machine, so nothing is tried' }
  if ($all.Count -eq 0) { throw "there are no cases for machine $machine" }
  for ($i = 0; $i -lt $all.Count; $i++) {
    $c = $all[$i]; $name = $c.name; $mark = J $w "turn-$name"; $cut = $c.flags -contains 'cut'
    # How often it was begun. 9 is for one that is over.
    $t = 0; if (Test-Path $mark) { [void][int]::TryParse((Peek $mark), [ref]$t) }
    if ($t -eq 9) { continue }
    # What the host found when it counted counts too.
    $faults = @($all | Where-Object { Test-Path (J $w "fault-$($_.name)") } | ForEach-Object { $_.name }) + @((Peek (J $src 'failed.txt')) -split "`r?`n" | Where-Object { $_ })
    # The cases that it needs have all been over and without a fault. One that is not among those of this machine is not asked about.
    $needs = @($c.flags | Where-Object { $_ -like 'needs:*' } | ForEach-Object { $_.Substring(6) })
    $lacks = @($all | Where-Object { $x = $_.name; @($needs | Where-Object { $x -eq $_ -or $x.StartsWith("$_-") }).Count -and ($faults -contains $x -or -not (Test-Path (J $w "good-$x"))) } | ForEach-Object { $_.name })
    if ($lacks.Count) { Log "SKIPPED $name, because it needs $($lacks -join ' '), and that did not hold"; Mark (J $w "fault-$name") 1; Mark $mark 9; continue }
    # One that is cut off on purpose begins two times. All others begin once: one that the machine did not get through is red, and says nothing more.
    if ($t -ge $(if ($cut) { 2 } else { 1 })) { Log "LATE $name the machine stood still or was cut off in it $t times, so it is not tried again" }
    else {
      Fresh $machine $faults.Count
      Mark $mark ($t + 1); Log "BEGINS $name turn $($t + 1)"
      $x = Script 'guest.ps1' "-Case $name"; [void]$x.Handle
      $most = $c.minutes * 60; if ($env:GUEST_CASE) { $most = [int]$env:GUEST_CASE }
      if (-not $x.WaitForExit($most * 1000)) { EndAll $x; Log "LATE $name it was not done after $most s, and was ended" }
      elseif ((Peek $log) -notmatch "(?m)^[\d:]+ (ENDED|BROKEN|STOPPED) $name\b") { EndAll; Log "BROKEN $name its process ended with $($x.ExitCode), and did not say how it went" }
    }
    # The host reads which one is next, because that can need another speed of the disk.
    $fault = (Peek $log) -match "(?m)^[\d:]+ (FAIL|UNSURE|BROKEN|LATE) $name\b"; Mark (J $w "$(if ($fault) { 'fault' } else { 'good' })-$name") 1
    if ($fault) { Proof $name; if ($machine -eq 'B') { Rescue $name } }
    Mark $mark 9; $next = if ($i + 1 -lt $all.Count) { $all[$i + 1].name } else { 'nothing' }
    # After a fault the next one gets a cold start too, so that nothing in the memory of Windows is left of it.
    if (($c.flags -contains 'off' -or $fault) -and $next -ne 'nothing') { Log "NEXT $next"; Off }
  }
  Log 'ALL CASES DONE'
  if ($again) { foreach ($c in $looks) { $x = Script 'guest.ps1' "-Case $($c.name)"; [void]$x.Handle; if (-not $x.WaitForExit($c.minutes * 60000)) { EndAll $x; Log "SEEN only looked at: $($c.name) was not done after $($c.minutes) minutes" } } }
} catch { Log "BROKEN $(if ($script:shared) { 'everything' } else { 'machine' }) $(Fault $_)" }
Off
