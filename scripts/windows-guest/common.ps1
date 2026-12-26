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
  foreach ($p in @(Get-Process mail, mail-app -ErrorAction SilentlyContinue)) { try { $p.Kill(); [void]$p.WaitForExit(10000) } catch { } }
  Start-Sleep -Milliseconds 150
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
