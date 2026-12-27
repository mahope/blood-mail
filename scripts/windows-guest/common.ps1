# What the scripts for the parts share. Each of them reads it with a dot after it has made $src, $w, $log, Log and Check.

# All of a file that a program can replace at the same time, with as little as possible in its way: whoever asks again and again rests in between. Text fails when it cannot be read, and Peek says nothing then.
function Text($f) { $s = [IO.File]::Open($f, 'Open', 'Read', 'ReadWrite, Delete'); try { (New-Object IO.StreamReader $s).ReadToEnd() } finally { $s.Close() } }
function Peek($f) { try { Text $f } catch { '' } }
function State($dir) {
  for ($i = 0; $i -lt 20; $i++) {
    if (-not (Test-Path "$dir\versions\state")) { return 'no state' }
    $t = Peek "$dir\versions\state"; if ($t) { return ($t -replace "`n", ' / ') }
    Start-Sleep -Milliseconds 50
  }
  return 'the state cannot be read'
}
# The sum of a file, or 'none'. A virus scanner can hold it for a moment. A sum that is not known is never compared.
function Hash($f) {
  if (-not (Test-Path $f -PathType Leaf)) { return 'none' }
  for ($i = 0; $i -lt 20; $i++) { $h = (Get-FileHash $f -ErrorAction SilentlyContinue).Hash; if ($h) { return $h }; Start-Sleep -Milliseconds 300 }
  throw "$f cannot be read, so it cannot be compared"
}
# Makes a folder what another one is.
function Again($from, $to) {
  for ($i = 0; $i -lt 10; $i++) { try { if (Test-Path $to) { Remove-Item $to -Recurse -Force -ErrorAction Stop }; Copy-Item $from $to -Recurse -ErrorAction Stop; return } catch { Start-Sleep -Milliseconds 300 } }
  throw "$to could not be put back as it was"
}
# Closes a folder to others, as the program does with those that it makes. It uses no version from a folder that has its rights from the one above.
function Shut($folder) {
  [void](& icacls $folder /inheritance:r /grant:r "test:(OI)(CI)F" /grant:r "*S-1-5-18:(OI)(CI)F" /grant:r "*S-1-5-32-544:(OI)(CI)F" 2>&1)
  if (-not (Get-Acl $folder).AreAccessRulesProtected) { throw "$folder could not be closed to others" }
}
# Ends the program that was started, and then the one that it started, so that the first does not see the other end and begin once more.
function EndMail($x) {
  if ($x) { try { $x.Kill(); [void]$x.WaitForExit(10000) } catch { } }
  # One that was just being started is not in the first list, so it looks until there are none two times.
  $none = 0
  for ($i = 0; $i -lt 50 -and $none -lt 2; $i++) {
    $all = @(Get-Process mail, mail-app -ErrorAction SilentlyContinue)
    foreach ($p in $all) { try { $p.Kill(); [void]$p.WaitForExit(10000) } catch { } }
    if ($all.Count -eq 0) { $none++ } else { $none = 0 }
    Start-Sleep -Milliseconds 75
  }
}
# The version in versions\0.1.4 that the installed program $x has started, or nothing yet.
function Inner($x) {
  foreach ($c in [Diagnostics.Process]::GetProcessesByName('mail')) { try { if ($c.Id -ne $x.Id -and $c.MainModule.FileName -like '*\versions\0.1.4\*') { [void]$c.Handle; return $c } } catch { } }
}
# Ends the version on trial, and at once the installed program, before it can begin once more. Waiting in between would give it time for that.
function Strike($x, $inner) { if ($inner) { try { $inner.Kill() } catch { } }; try { $x.Kill() } catch { }; EndMail $x }
# Waits until $sign says that the version on trial is at the right place, and ends it there after $late ms. Says whether the sign was seen.
# It rests between two looks, so that it is not in the way of files that are given another name.
function KillAt($x, $sign, $seconds, $late = 0) {
  [void]$x.Handle; $inner = $null; $seen = $false; $limit = (Get-Date).AddSeconds($seconds)
  while (-not $seen -and (Get-Date) -lt $limit -and -not $x.HasExited) {
    if (-not $inner) { $inner = Inner $x }
    $seen = [bool](& $sign); if (-not $seen) { Start-Sleep -Milliseconds 5 }
  }
  if ($seen -and -not $inner) { $inner = Inner $x }
  if ($seen -and $late -gt 0) { Start-Sleep -Milliseconds $late }
  Strike $x $inner
  return $seen
}
# Something that could not be decided here. It is not a fault in the program, and not a pass.
function Unsure($what, $why) { Log "RESULT UNDECIDED ${what}: $why" }
# Every way out of a script goes through this.
function Off { EndMail $null; Start-Sleep 3; Stop-Computer -Force; exit }
# The letter of a disk with this name, as in 'E:'. disks.ps1 has given it one. Without a letter there is nothing to try.
function Drive($label) {
  $found = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.VolumeLabel -eq $label })
  if ($found.Count -eq 1 -and $found[0].Name -match '^[A-Z]:\\$') { return $found[0].Name.Substring(0, 2) }
  Unsure "the disk $label" "there are $($found.Count) with a letter, and there has to be one. $((Peek "$env:ProgramData\guest\disks.txt") -replace '\s+', ' ')"
  Off
}
# Another process ends this one when its time is over, says so in the log, and turns the machine off. It does that also when this one waits.
function Watch($minutes) {
  $list = '-NoProfile -ExecutionPolicy Bypass -File "{0}\watch.ps1" {1} {2} "{3}" "{0}\{4}"' -f $src.TrimEnd('\'), $PID, $minutes, $log, (Split-Path -Leaf $log)
  Start-Process powershell.exe -ArgumentList $list -WindowStyle Hidden
}
# What a command lists, sorted: subjects, for a draft also its text, and for a message that waits also when it leaves. One that is there twice
# is said twice, a thread of more than one message says how many, and another receiver than the right one is said.
function Subjects($dir, $command, $field) {
  $r = Mail $dir @($command, '--json')
  $line = @($r.said -split "`r?`n" | Where-Object { $_.StartsWith('{') })
  if ($r.code -ne 0 -or $line.Count -ne 1) { return "$command did not answer: $($r.code) $($r.said)" }
  $rows = @(($line[0] | ConvertFrom-Json).$field | Where-Object { $_ })
  $names = foreach ($row in $rows) {
    if ($field -eq 'threads') { $name = $row.from_message.subject; if ($row.count -ne 1) { $name += "*$($row.count)" }; $name; continue }
    if ($field -eq 'drafts') { $name = "$($row.from_message.subject)=$($row.from_message.body.Trim())"; $to = $row.from_message.to } else { $name = "$($row.subject)=$($row.leaves)"; $to = $row.to }
    if ($to -cne 'bo@example.test') { $name += " to $to" }; $name
  }
  return (@($names) | Sort-Object) -join ','
}
# Exactly these messages, drafts and messages that wait to be sent: nothing is gone, and nothing is there twice.
function Exact($when, $dir, $threads, $drafts, $waits) {
  $t = Subjects $dir 'list' 'threads'; $d = Subjects $dir 'drafts' 'drafts'; $s = Subjects $dir 'scheduled' 'scheduled'
  Check "EXACT ${when}: each message, draft and waiting message once, and no other" ($t -ceq $threads -and $d -ceq $drafts -and $s -ceq $waits) "messages: $t (not $threads), drafts: $d (not $drafts), waiting: $s (not $waits)"
}
