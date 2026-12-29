# What the cases share. guest.ps1 reads it with a dot, and has made $src (the stick), $w (a folder of the user) and $script:case before that.
# It runs in the PowerShell 5.1 of Windows, and in PowerShell 7 on Linux for the rehearsal. What differs is in the first part.
#
# What is said, one line for each thing, and what it means. verdict.py reads it.
#   PASS CASE POINT      it held each time that it was looked at
#   FAIL CASE POINT      the program did something wrong. The case ends there, and is STOPPED
#   SKIPPED CASE         it needs another case that did not hold, so it was not begun
#   UNSURE CASE POINT    it could not be decided here. That is no pass. Also when a program did not answer in its time: that can be the machine or the program
#   BROKEN CASE          this trial went wrong itself, and says nothing about the program
#   LATE CASE            it was not done in its time, and was ended
#   NOT TRIED CASE POINT Windows itself refused to do what the case needs first. Only a point with a ~ in cases.txt may end so
#   KNOWN P3 CASE        a fault of the program that is written down already was seen. That is no pass, and it has to be seen
#   NOT COVERED CASE POINT, SEEN, and lines that begin with three spaces are for whoever reads it

$ErrorActionPreference = 'Continue'
$win = $env:OS -eq 'Windows_NT'
$utf = New-Object Text.UTF8Encoding $false
$NEW = '0.1.6'; $FORMAT = 18; $SPARE = 67108864
# The same as a pattern, so that the number stands in one place only.
$NEWR = [regex]::Escape($NEW)
$old = @{ v010 = @{ v = 'v010'; n = '0.1.0'; f = 14 }; v011 = @{ v = 'v011'; n = '0.1.1'; f = 15 }; v012 = @{ v = 'v012'; n = '0.1.2'; f = 15 }; v013 = @{ v = 'v013'; n = '0.1.3'; f = 17 } }
$tally = @{}; $wrong = @{}

# ---- what is another thing in the rehearsal

function J { [IO.Path]::Combine([string[]]$args) }
# How long something may take. The rehearsal does not wait as long for a program that hangs.
function Cap($seconds) { if ($env:GUEST_MOST) { [Math]::Min([int]$env:GUEST_MOST, $seconds) } else { $seconds } }
# Writes this to the first serial port, or fails. In the rehearsal GUEST_DEAF says how many times in a row the port does not work.
function Send($t, $try) {
  if (-not $win) { if ($try -le [int]$env:GUEST_DEAF) { throw 'the port is not there' }; [IO.File]::AppendAllText($env:GUEST_SERIAL, $t, $utf); return }
  $p = New-Object IO.Ports.SerialPort 'COM1', 115200
  try {
    $p.WriteTimeout = 3000; $p.Encoding = $utf; $p.Open(); $p.Write($t)
    for ($i = 0; $i -lt 300 -and $p.BytesToWrite -gt 0; $i++) { Start-Sleep -Milliseconds 10 }
    if ($p.BytesToWrite -gt 0) { throw 'the port did not take all of it' }
  } finally { try { $p.Dispose() } catch { } }
}
# Each line goes out of the machine at once, and is tried three times. What is on the disks can be gone when the machine is cut off. A line that
# could not be said waits in a file, and goes before the next one.
function Tell($t) {
  $late = J $w 'unsaid.txt'; $is = There $late; $say = "$t`n"; if ($is) { $say = "$(Peek $late)$say" }
  for ($try = 1; $try -le 3; $try++) {
    try { Send $say $try; if ($is) { Remove-Item $late -Force }; return } catch { Start-Sleep -Milliseconds 200 }
    # A line that was broken off ends first, so that it is not a part of the next one.
    if ($try -eq 1) { $say = "`n$say" }
  }
  try { [IO.File]::AppendAllText($late, "$t`n", $utf) } catch { }
}
# The files of the runtime of Visual C++ in the folders of this path, and in these. Those of .NET have nearly the same names, are a part of
# Windows, and no program of ours asks for them.
function Runtimes($path, $more) {
  $where = @($path -split "$([IO.Path]::PathSeparator)") + @($more) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique
  foreach ($d in $where) { foreach ($x in @(Get-ChildItem -LiteralPath $d -File -ErrorAction SilentlyContinue)) { if ($x.Name -match '^(vcruntime|msvcp)140.*\.dll$' -and $x.Name -notmatch '_clr0400\.dll$') { $x.FullName } } }
}
# All programs of ours that run now.
function Ours { foreach ($n in $(if ($win) { 'mail', 'mail-app' } else { 'mail.exe', 'mail-app.exe' })) { [Diagnostics.Process]::GetProcessesByName($n) } }
function PathOf($p) { try { if ($win) { $p.MainModule.FileName } else { [IO.File]::ReadAllText("/proc/$($p.Id)/cmdline").Replace([char]0, ' ') } } catch { '' } }
# Closes a folder to others, as the program does with those that it makes. It uses no version from a folder that has its rights from the one above.
function Shut($folder) {
  if (-not $win) { [void](& chmod 700 $folder); return }
  [void](& icacls $folder /inheritance:r /grant:r 'test:(OI)(CI)F' /grant:r '*S-1-5-18:(OI)(CI)F' /grant:r '*S-1-5-32-544:(OI)(CI)F' 2>&1)
  if (-not (Get-Acl $folder).AreAccessRulesProtected) { throw "$folder could not be closed to others" }
}
# The folder at the top of a disk with this name. disks.ps1 has given it a letter.
function Drive($label) {
  if (-not $win) { return (J $env:GUEST_DISKS $label) }
  $found = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.VolumeLabel -eq $label })
  if ($found.Count -ne 1) { throw "there are $($found.Count) disks with the name $label, and there has to be one`n$(Peek "$env:ProgramData\guest\disks.txt")" }
  return $found[0].Name
}
# How many bytes are free. In the rehearsal a file says it, or how large the disk is, and else it is a large number without what is in the folder.
function Room($top) {
  if ($win) { return (New-Object IO.DriveInfo $top).AvailableFreeSpace }
  $f = J $top '.free'; if (Test-Path $f) { return [int64](Text $f) }
  $f = J $top '.size'; $all = if (Test-Path $f) { [int64](Text $f) } else { 1000000000000 }
  # What `Drop` has removed can still take its room for a moment there.
  $n, $until = (Peek (J $top '.late')) -split ' '; if ($until -and (Seconds) -lt [int64]$until) { $all -= [int64]$n }
  return $all - [int64]((& du -sb $top) -split '\s')[0]
}
# Waits until a disk has so much room, but not for longer than $most s, and says how long it took. Windows gives the room of a file that was removed back only
# when nobody has it open any more, as a virus scanner can. Gives how much is free then, and whoever asks sees whether that is enough.
function RoomFor($top, $bytes, $most) {
  $clock = [Diagnostics.Stopwatch]::StartNew(); $free = Room $top; if ($free -ge $bytes) { return $free }
  while ($free -lt $bytes -and $clock.Elapsed.TotalSeconds -lt (Cap $most)) { Start-Sleep -Milliseconds 500; $free = Room $top }
  Log "SEEN it waited $([int]$clock.Elapsed.TotalSeconds) s for room on the disk, and then $free bytes were free"; return $free
}
# Removes a large file. GUEST_SLOWROOM is for the rehearsal: so many seconds pass until its room is free.
function Drop($file) {
  $n = [Math]::Max([int64]0, [int64](Size $file)); Gone $file; if ($win -or -not $env:GUEST_SLOWROOM) { return }
  $f = J ([IO.Path]::GetDirectoryName([IO.Path]::GetDirectoryName($file))) '.late'; $was, $until = (Peek $f) -split ' '; if ($until -and (Seconds) -lt [int64]$until) { $n += [int64]$was }
  Write-Text $f "$n $((Seconds) + [int]$env:GUEST_SLOWROOM)"
}
# Leaves this much room on a disk, with a file that takes the rest.
function LeaveRoom($top, $bytes) {
  if (-not $win) { [IO.File]::WriteAllText((J $top '.free'), "$bytes"); return }
  FreeRoom $top; $fill = (Room $top) - $bytes; if ($fill -le 0) { throw "there are only $(Room $top) bytes free on the disk, and $bytes are asked for" }
  $s = [IO.File]::Create((J $top 'fill')); try { $s.SetLength($fill) } finally { $s.Close() }
  $is = Room $top; if ([Math]::Abs($is - $bytes) -gt 4MB) { throw "$is bytes are free on the disk, and not $bytes" }
}
function FreeRoom($top) { foreach ($n in 'fill', '.free') { $f = J $top $n; Gone $f } }
# Has a file open as a virus scanner or a backup does that lets others read and write, and not remove or rename. There is no such thing on
# Linux, so there a file beside it tells the program of the rehearsal. With GUEST_LOOSE that one is missing, as if holding it did nothing.
function Hold($file) {
  $s = [IO.File]::Open($file, 'Open', 'Read', 'ReadWrite')
  if (-not $win -and -not $env:GUEST_LOOSE) { [IO.File]::WriteAllText("$file.held", '') }
  return @{ s = $s; mark = "$file.held" }
}
function LetGo($h) { if ($h) { $h.s.Close(); if (-not $win -and (Test-Path $h.mark)) { Remove-Item $h.mark -Force } } }
# Turns the machine off. In the rehearsal this script only ends.
function Off { EndAll; Start-Sleep 3; if ($win) { Stop-Computer -Force; Start-Sleep 60 }; exit }

# ---- what is said

# Everybody can read the log and what is kept, so nothing of what a program or Windows says is shown as it is. Only what is on public.txt is, and
# this is the one place where that is seen to: `Log` is the only way to the screen, the file and the port. The whole answer stays in the memory of
# this script, and all decisions are made from it before. public.py looks at each line once more on the host.
# Whoever has something to say gives each part on a line of its own: first the words of the trial, and then the answers. A part is shown when all of
# it is on the list, and otherwise only how long it was.
function Allowed {
  $names = [ordered]@{}; $kinds = @{ lead = @(); part = @() }
  foreach ($l in [IO.File]::ReadAllLines([IO.Path]::Combine($PSScriptRoot, 'public.txt'))) {
    if (-not $l.Trim() -or $l.StartsWith('#')) { continue }
    $kind, $rest = $l -split ' ', 2; $called = ''; if ($kind -eq 'name') { $called, $rest = $rest -split ' ', 2 }
    foreach ($x in $names.Keys) { $rest = $rest.Replace("{$x}", "(?:$($names[$x]))") }
    if ($rest -cmatch '\{[A-Z]') { throw 'a name on the list is not known' }
    if ($called) { $names[$called] = $rest } else { $kinds[$kind] += $rest }
  }
  $most = [TimeSpan]::FromSeconds(5); $how = [Text.RegularExpressions.RegexOptions]::CultureInvariant
  New-Object Text.RegularExpressions.Regex "\A(?:$($kinds['lead'] -join '|'))", $how, $most
  New-Object Text.RegularExpressions.Regex "\A(?:$($kinds['part'] -join '|'))\z", $how, $most
}
$allowedLead, $allowedPart = Allowed
# Without the folders in front that are different on each computer, and without letters that are not ASCII in the name of the one that has them.
function Near($t) {
  $t = $t.Replace("Min post $([char]0xE6)$([char]0xF8)$([char]0xE5)", 'letters')
  foreach ($top in $w, $src, $env:GUEST_DISKS) { if ($top) { $top = $top.TrimEnd('\', '/'); $t = $t.Replace("$top\", '').Replace("$top/", '') } }
  if ($win) { $t = $t -creplace '(?<![A-Za-z])[D-Z]:[\\/]', '' }
  return $t
}
# One part of an answer: as it is when all of it is on the list, and otherwise what kind of thing it was and how long.
function Piece($l) {
  $l = ($l -replace '\s+', ' ').Trim(); if (-not $l) { return }
  if ($allowedPart.IsMatch($l)) { return $l }
  # A line of `mail list`: a number, a day, somebody, and the subject.
  if ($l -cmatch '^(?:[*!] ?){0,2}[0-9]{1,19} 20[0-9]{2}-[0-9]{2}-[0-9]{2} (?:Bo|Person [0-9]{1,3}) ([a-z0-9]{1,10})(?: \+[0-9]{1,3})?$' -and $allowedPart.IsMatch("listed $($Matches[1])")) { return "listed $($Matches[1])" }
  if ($l.StartsWith('{')) {
    if ($l -cmatch '^\{"error":"([^"\\]{1,900})"\}$' -and $allowedPart.IsMatch("JSON error: $($Matches[1])")) { return "JSON error: $($Matches[1])" }
    return "JSON, $($l.Length) characters"
  }
  # What `Names` puts beside each other.
  $two = @($l -split '(?:^| )\|(?: |$)'); if ($two.Count -gt 1) { foreach ($x in $two) { Piece $x }; return }
  return "an answer that is not on the list, $($l.Length) characters"
}
function Public($t) {
  $t = Near "$t"; $m = $allowedLead.Match($t); $first = $m.Value; $all = @()
  foreach ($l in $t.Substring($m.Length) -split '[\r\n]+') { $all += @(Piece $l) }
  if ($all.Count -gt 60) { $all = $all[0..59] + "and $($all.Count - 60) more" }
  # A line without a beginning that the host knows is one that is only for whoever reads it.
  if (-not $first) { $first = '   ' }
  return ("$first$(if ($all.Count -and -not $first.EndsWith(' ')) { ' ' })$($all -join ' // ')")
}
$log = J $w 'result.txt'
# With $only it is the one that is only looked at, and nothing that it says may count. See cases.txt.
function Log($t) {
  if ($script:only) { $t = "SEEN only looked at: $t" }
  try { $l = Public $t } catch { $l = 'BROKEN everything a line of the trial could not be looked at' }
  $l = "$(Get-Date -Format HH:mm:ss) $l"; Write-Host $l; [IO.File]::AppendAllText($log, "$l`n", $utf); Tell $l
}
# A fault that nobody expected, or one of these scripts: its words, what kind it is, and where it was. `Log` shows the words only when they are ours.
function Fault($e) {
  $x = $e.Exception; if ($x) { $x = $x.GetBaseException() }
  $at = @([regex]::Matches("$($e.ScriptStackTrace)", '([a-z]+\.ps1): line ([0-9]+)') | ForEach-Object { "$($_.Groups[1].Value) $($_.Groups[2].Value)" })
  return "$e`n$(if ($x) { "it is a $($x.GetType().Name) with the number 0x$($x.HResult.ToString('X8'))" })`n$(if ($at.Count) { "at $(($at | Select-Object -First 20) -join ', ')" })"
}
# Looks at one point. It can be looked at many times, and `Points` says at the end that it held.
function Must($point, $ok, $why = '') {
  if ($null -eq $tally[$point]) { $tally[$point] = 0; $wrong[$point] = 0 }
  $tally[$point]++
  if (-not $ok) {
    $wrong[$point]++; Log "FAIL $script:case $point $why"
    # What comes after a fault has another store before it than it thinks. The rehearsal can go on, to see more than one of them.
    if (-not $script:only -and ($win -or -not $env:GUEST_GOES_ON)) { $script:stopped = $true; throw 'the case ends at its first fault' }
  }
}
function Unsure($point, $why) { $wrong[$point] = 1; if ($null -eq $tally[$point]) { $tally[$point] = 0 }; Log "UNSURE $script:case $point $why" }
# The same for what nothing can come after: the case ends there too.
function Undecided($point, $why) { Unsure $point $why; if (-not $script:only) { $script:stopped = $true; throw 'the case ends at its first fault' } }
function NotCovered($point, $why) { Log "NOT COVERED $script:case $point $why" }
function NotTried($point, $why) { Log "NOT TRIED $script:case $point $why" }
function Points { foreach ($p in ($tally.Keys | Sort-Object)) { if ($wrong[$p] -eq 0 -and $tally[$p] -gt 0) { Log "PASS $script:case $p, $($tally[$p]) times" } } }

# ---- from one case to the next

# For what can be wrong for all three machines: it ends all of them. Whatever else goes wrong between two cases ends only this one. See STOPS.md.
function Shared($why) { $script:shared = $true; throw $why }
# The files on the stick that were made on this computer alone. All others are what the three machines have in common: the programs, the scripts and the runtime.
$ofHere = '^(v01[0-3](-kill|-kill-log|-kill-again)?\.(db|wal)|leaves\.txt|big\.sum|what\.txt)$'
# Sees that a case begins with nothing left of another: no program of ours, and nothing on the small disk. After a fault the files on the stick,
# which all cases take their programs and stores from, have to be the ones that the host gave too. If not, nothing more is tried here. They are compared once
# for each case that had a fault, before the next one begins, so the time for it has a limit: see run.sh.
function Fresh($machine, $faults) {
  EndAll; $left = @(Ours); if ($left.Count) { throw "$($left.Count) programs of ours still run between two cases" }
  if ($machine -eq 'B') { $top = Drive 'SMALL'; foreach ($n in 'data', 'fill', '.free') { if (Test-Path (J $top $n)) { throw "$n is left on the small disk between two cases" } } }
  $been = J $w 'compared.txt'; $names = @((Peek $been) -split "`n"); $more = @($faults | Where-Object { $names -cnotcontains $_ } | Select-Object -Unique); if (-not $more.Count) { return }
  # The large store is on a disk of its own. To read it takes a minute or two, and only after a fault.
  if ($machine -eq 'C' -and (Hash (J (Drive 'BIG') 'big.db')) -ne (Text (J $src 'big.sum')).Trim()) { throw 'big.db is not what it was before the fault' }
  $n = 0
  foreach ($line in (Text (J $src 'sums.txt')) -split "`r?`n") {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { continue }
    $sum = $Matches[1]; $file = $Matches[2]; $n++; if ((Hash (J $src $file)) -eq $sum) { continue }
    # One that cannot be read says nothing about the others. One that is another than all three were given does.
    $why = "$file is not what it was before the fault"; if ($file -match $ofHere) { throw $why } else { Shared $why }
  }
  if ($n -lt 10) { throw "only $n files could be compared after the fault" }
  [IO.File]::AppendAllText($been, "$($more -join "`n")`n", $utf); Log "SEEN $n files are as they were before the fault"
}

# ---- files

# All of a file that a program can replace at the same time, with as little as possible in its way. Text fails when it cannot be read, and Peek says nothing then.
function Text($f) { $s = [IO.File]::Open($f, 'Open', 'Read', 'ReadWrite, Delete'); try { (New-Object IO.StreamReader $s).ReadToEnd() } finally { $s.Close() } }
function Peek($f) { try { Text $f } catch { '' } }
function Write-Text($f, $t) { [IO.File]::WriteAllText($f, $t, $utf) }
function There($f) { [IO.File]::Exists($f) }
# -1 for no file.
function Size($f) { try { $i = New-Object IO.FileInfo $f; if ($i.Exists) { return $i.Length } } catch { }; return -1 }
# The sum of a file, or 'none'. A virus scanner can hold it for a moment. A sum that is not known is never compared.
function Hash($f) {
  if (-not (There $f)) { return 'none' }
  for ($i = 0; $i -lt 20; $i++) {
    try {
      $s = New-Object IO.FileStream $f, ([IO.FileMode]::Open), ([IO.FileAccess]::Read), ([IO.FileShare]'ReadWrite, Delete'), 4194304
      $a = [Security.Cryptography.SHA256]::Create()
      try { return ([BitConverter]::ToString($a.ComputeHash($s)) -replace '-', '').ToLower() } finally { $s.Close(); $a.Dispose() }
    } catch { Start-Sleep -Milliseconds 300 }
  }
  throw "$f cannot be read, so it cannot be compared"
}
# The number of the format in the first page of a store, read from the file itself. 0 when it is no store.
function FormatOf($f) {
  try {
    $s = [IO.File]::Open($f, 'Open', 'Read', 'ReadWrite, Delete')
    try { $b = New-Object byte[] 64; if ($s.Read($b, 0, 64) -lt 64 -or [Text.Encoding]::ASCII.GetString($b, 0, 15) -ne 'SQLite format 3') { return 0 } } finally { $s.Close() }
    return ([int]$b[60] -shl 24) + ([int]$b[61] -shl 16) + ([int]$b[62] -shl 8) + [int]$b[63]
  } catch { return 0 }
}
# Copies a file, and has it on the disk itself when it comes back. A machine that is cut off loses what is only in the memory of Windows, and
# that would look like a fault of the program.
function CopyFirm($from, $to) { [IO.File]::Copy($from, $to, $true); Firm $to }
function Firm($f) {
  # A program that has just ended can be held for a moment.
  for ($i = 1; ; $i++) {
    try { $s = New-Object IO.FileStream $f, ([IO.FileMode]::Open), ([IO.FileAccess]::ReadWrite), ([IO.FileShare]::ReadWrite); try { $s.Flush($true) } finally { $s.Close() }; return }
    catch { if ($i -ge 20) { throw }; Start-Sleep -Milliseconds 300 }
  }
}
function Mark($f, $t) { Write-Text $f "$t"; Firm $f }

# ---- the programs

# How often each command was given to a store since it was put there, and when. Each of them writes one line in the log of the store, and count.py lets no
# others be there: see content.py. It is on the disk before the command is given, because a case can go on in another start of the machine. `-` is for a
# store that was put there again, and + is before a command that ended well. Its line has to be there. One that was ended can have it or not.
# `=` is where the update makes its copy, and `<` where that copy is the store again, with the lines that it had then and no others. ~ is before a command that
# was refused before the store could be used, so that it has no line. `update back` without `copy` is refused after the store was used, and that it was refused
# is how it ends well: it leaves two lines and what went wrong, and content.py wants exactly those.
function Seconds { [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
function Called($db, $what) {
  $s = New-Object IO.FileStream (J $w 'calls.txt'), ([IO.FileMode]::Append); try { $b = $utf.GetBytes("$db`t$what`t$(Seconds)`n"); $s.Write($b, 0, $b.Length); $s.Flush($true) } finally { $s.Close() }
}
function Anew($db) { Called $db '-' }
# As the end of a rule: ` calls:list=1-2,write=1 since:1800000000-1800000060`, or nothing. With $always the time is there also when no command was given.
function Calls($db, $always = $false) {
  $n = [ordered]@{}; $well = @{}; $from = 0; $mine = @(); $copy = @(); if (-not (There (J $w 'calls.txt'))) { return '' }
  foreach ($l in [IO.File]::ReadAllLines((J $w 'calls.txt'), $utf)) {
    $at, $what, $time = $l -split "`t"; if ($at -cne $db) { continue }
    if ($what -eq '=') { $copy = @($mine); continue }
    if ($what -eq '<' -and $copy.Count) { $mine = @($copy); continue }
    if ($what -eq '-' -or $what -eq '<') { $mine = @("-`t$time") } else { $mine += "$what`t$time" }
  }
  foreach ($l in $mine) {
    $what, $time = $l -split "`t"; if (-not $from) { $from = $time }
    if ($what -eq '-') { continue }
    if ($what.StartsWith('~')) { $what = $what.Substring(1); $n[$what] = [int]$n[$what] - 1; if ($n[$what] -le 0) { $n.Remove($what) } }
    elseif ($what.StartsWith('+')) { $what = $what.Substring(1); $well[$what] = 1 + [int]$well[$what] } else { $n[$what] = 1 + [int]$n[$what] }
  }
  if (-not $n.Count -and -not $always) { return '' }
  $times = @($n.Keys | ForEach-Object { $least = [int]$well[$_]; if ($least -eq $n[$_]) { "$_=$least" } else { "$_=$least-$($n[$_])" } }) -join ','
  return "$(if ($times) { " calls:$times" }) since:$from-$(Seconds)"
}
# Starts a program. What it says is read all the time, because one that nobody reads stands still.
function Launch($exe, $list) {
  $what = ''; $db = ''
  if ($list.Count -gt 2 -and $list[0] -eq '--store') {
    $say = @($list | Select-Object -Skip 2 | Where-Object { $_ -ne '--json' }); $what = $say[0]; if (($say -join ' ') -ceq 'update back') { $what = 'update-back' }
    if ('list', 'drafts', 'scheduled', 'search', 'write', 'import', 'update-back' -contains $what) { $db = $list[1]; Called $db $what }
  }
  $i = New-Object Diagnostics.ProcessStartInfo $exe
  $i.Arguments = ($list | ForEach-Object { '"' + $_ + '"' }) -join ' '
  $i.UseShellExecute = $false; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true; $i.CreateNoWindow = $true
  $i.StandardOutputEncoding = $utf; $i.StandardErrorEncoding = $utf
  $x = [Diagnostics.Process]::Start($i)
  return @{ x = $x; o = $x.StandardOutput.ReadToEndAsync(); e = $x.StandardError.ReadToEndAsync(); db = $db; what = $what }
}
# The answer of a program is read here and nowhere else, all of it at once, and it goes no further than $r.said and $r.out. `Log` is what shows it.
# Waits for it. One that does not end in its time can be a fault of the program or a machine that is too slow, and nobody can see here which of them.
# KillAt has the other place: what an update said that ended by itself before it could be killed.
function Finish($p, $seconds, $what) {
  if (-not $p.x.WaitForExit((Cap $seconds) * 1000)) {
    EndAll $p.x; Undecided 'answers' "$what did not answer in $(Cap $seconds) s, and that can be the machine or the program"; return @{ code = 'HUNG'; said = '' }
  }
  # A program that it started can still have the other end, and then there would be no end to this.
  if (-not ($p.o.Wait(20000) -and $p.e.Wait(20000))) { Undecided 'answers' "$what ended, and something that it started did not, so what it said is not known"; return @{ code = 'HUNG'; said = '' } }
  if ($p.db -and $p.x.ExitCode -eq [int]($p.what -eq 'update-back')) { Called $p.db "+$($p.what)" }
  return @{ code = $p.x.ExitCode; said = ($p.o.Result + $p.e.Result).Trim(); out = $p.o.Result }
}
function Say($f, $list, $seconds = 120) {
  $r = Finish (Launch $f.exe (@('--store', $f.db) + $list)) $seconds "mail $($list -join ' ')"
  Log "   $($f.name): mail $($list -join ' ') -> $($r.code):`n$($r.said)"; return $r
}
# Ends the program that was started, and then all others, so that the first does not see another end and begin once more.
function EndAll($x) {
  if ($x) { try { $x.Kill(); [void]$x.WaitForExit(10000) } catch { } }
  # One that was just being started is not in the first list, so it looks until there are none two times.
  $none = 0
  for ($i = 0; $i -lt 50 -and $none -lt 2; $i++) {
    $all = @(Ours); foreach ($p in $all) { try { $p.Kill(); [void]$p.WaitForExit(10000) } catch { } }
    if ($all.Count -eq 0) { $none++ } else { $none = 0 }
    Start-Sleep -Milliseconds 75
  }
}
# The new version that the installed program $x has started, or nothing yet.
function Inner($x) { foreach ($c in Ours) { if ($c.Id -ne $x.Id -and (PathOf $c) -match "versions[\\/]${NEWR}[\\/]") { [void]$c.Handle; return $c } } }
# Ends the installed version, and at once the new one, as when a computer is turned off. Not the other way round: the installed one sees that the
# new one has ended, and can note its second start before it is ended itself. Then it was ended in both starts, and is given up by right.
function Strike($x, $inner) { try { $x.Kill() } catch { }; if ($inner) { try { $inner.Kill() } catch { } }; EndAll $x }

# ---- a folder with an installed program, and its mail

# Which folders with mail a case has, and which store of stores.sh was put there. `Proof` reads it when the case is over.
function Noted($data, $store = '') { [IO.File]::AppendAllText((J $w 'places.txt'), "$script:case`t$data`t$store`n", $utf) }
function Place($name, $v, $data = '') {
  $dir = J $w $name; if (-not $data) { $data = J $dir 'data' }; Noted $data
  return @{ name = $name; dir = $dir; data = $data; db = (J $data 'mail.db'); exe = (J $dir 'mail.exe'); versions = (J $dir 'versions'); state = (J $dir 'versions' 'state'); log = $false; old = $old[$v]; v = $v }
}
# Removes a folder. Windows can hold a program for a moment after it has ended. A link to another folder goes first, and not what is in that.
function Gone($folder) {
  $why = ''
  for ($i = 0; $i -lt 20; $i++) {
    if (-not (Test-Path $folder)) { return }
    try {
      foreach ($x in @(Get-ChildItem $folder -Force)) { if ($x.PSIsContainer -and ($x.Attributes -band [IO.FileAttributes]::ReparsePoint)) { [IO.Directory]::Delete($x.FullName) } }
      Remove-Item $folder -Recurse -Force -ErrorAction Stop; return
    } catch { $why = $_; Start-Sleep -Milliseconds 300 }
  }
  throw "$folder could not be removed`n$why"
}
function Install($f, $v = '') {
  if (-not $v) { $v = $f.v }
  Gone $f.dir
  foreach ($d in $f.dir, $f.data) { [void](New-Item -ItemType Directory $d -Force) }
  Copy-Item (J $src $v '*') $f.dir -Recurse
}
# The mail that a case begins with. The files are from stores.sh, and .wal is a log that is not in the store yet.
function Fill($f, $store) {
  $f.log = There (J $src "$store.wal"); $why = ''; Noted $f.data $store
  for ($i = 0; $i -lt 10; $i++) {
    try {
      Get-ChildItem $f.data -Force | Remove-Item -Recurse -Force -ErrorAction Stop
      CopyFirm (J $src "$store.db") $f.db; Anew $f.db; if (There (J $src "$store.wal")) { CopyFirm (J $src "$store.wal") "$($f.db)-wal" }
      return
    } catch { $why = $_; Start-Sleep -Milliseconds 300 }
  }
  throw "$($f.data) could not be put back as it was`n$why"
}
# Both files of a store, by their sums. A version before 0.1.2 leaves what it wrote in the log, so the sum of the store alone does not say all.
function LogOf($f) { $l = "$($f.db)-wal"; if ((Size $l) -gt 0) { Hash $l } else { '-' } }
function Both($f) { "$(Hash $f.db):$(LogOf $f)" }
# The files of a version, where the program puts what it has fetched.
function Put($f, $from = 'v016', $version = $NEW) {
  if (-not (Test-Path $f.versions)) { [void](New-Item -ItemType Directory $f.versions); Shut $f.versions }
  $to = J $f.versions $version; Gone $to
  Copy-Item (J $src $from) $to -Recurse; Shut $to
}
# What the version in use writes itself when it has fetched and approved another. There is no network here, so this script does it.
function Choose($f, $now = $NEW, $was = 0, $before = '', $lead = 'mail') { if (-not $was) { $was = $f.old.f }; Write-Text $f.state "mail versions 1`nnow $now`nbefore $was $before`ntrial 0 $lead`nend`n" }
function State($f) {
  if (-not (Test-Path $f.state)) { return 'no state' }
  for ($i = 0; $i -lt 20; $i++) { $t = Peek $f.state; if ($t) { return ($t.Trim() -replace "`n", ' / ') }; Start-Sleep -Milliseconds 50 }
  return 'the state cannot be read'
}
function Files($f) { (Get-ChildItem $f.data -Force -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { "$($_.Name)=$(if ($_.PSIsContainer) { 'folder' } else { $_.Length })" }) -join "`n" }
function Tale($f) { "$(State $f)`n$(Files $f)" }
function IsNew($f) { $s = State $f; $s -match "now ${NEWR} " -and $s -notmatch 'trial' }
# While there is a folder with this name, the new version can change the store and cannot end its trial. So both of its starts fail then.
function Block($f) { $b = "$($f.db).kept.from"; if (-not (Test-Path $b)) { [void](New-Item -ItemType Directory $b); Write-Text (J $b 'x') 'x' } }
function Unblock($f) { $b = "$($f.db).kept.from"; if (Test-Path $b -PathType Container) { Remove-Item $b -Recurse -Force } }
# The second copies, which nothing puts back.
function Originals($f) { @(Get-ChildItem $f.data -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^mail\.db\.original-[0-9a-f]{16}$' } | ForEach-Object { $_.FullName }) }
# A copy of the store from before, whole and byte for byte, or nothing.
function WholeCopy($f, $sum) { foreach ($c in @(Originals $f) + @("$($f.db).before", "$($f.db).kept")) { if ((Hash $c) -eq $sum) { return $c } } }

# Makes $link a link to a file, and gives how that ended and what was said about it. In the rehearsal GUEST_LINK can be `refused`, as Windows says to
# a user without the right to do it, `other` for another fault, or `lost` when nothing is said and nothing is made.
function LinkFile($link, $target) {
  if ($win) { $t = & cmd.exe /c mklink $link $target 2>&1; return @{ code = $LASTEXITCODE; said = "$t" } }
  switch ($env:GUEST_LINK) {
    'refused' { return @{ code = 1; said = 'You do not have sufficient privilege to perform this operation.' } }
    'other' { return @{ code = 1; said = 'The system cannot find the path specified.' } }
    'lost' { return @{ code = 0; said = '' } }
  }
  [void](New-Item -ItemType SymbolicLink -Path $link -Target $target); return @{ code = 0; said = 'made' }
}
function IsLink($f) { try { [bool]([IO.File]::GetAttributes($f) -band [IO.FileAttributes]::ReparsePoint) } catch { $false } }

# ---- which mail there is, as a program says it. count.py counts it too, without a program.

function Letter($name) {
  $f = J $w "$name.eml"
  Write-Text $f "From: Bo <bo@example.test>`r`nTo: me@example.test`r`nSubject: $name`r`nDate: Tue, 1 Dec 2026 10:00:00 +0100`r`nMessage-ID: <$name@example.test>`r`n`r`nHello from $name.`r`n"; return $f
}
function Sorted($list) { $a = [string[]]@($list | Where-Object { $_ }); [Array]::Sort($a, [StringComparer]::Ordinal); return $a -join ',' }
# Subjects, for a draft also its text, and for a message that waits when it leaves. One that is there twice is said twice, a thread of more
# than one message says how many, and another receiver than the right one is said.
function Subjects($f, $command, $field) {
  $r = Say $f @($command, '--json'); $line = @($r.said -split "`r?`n" | Where-Object { $_.StartsWith('{') })
  if ($r.code -ne 0 -or $line.Count -ne 1) { return "$command did not answer: $($r.code)`n$($r.said)`n" }
  $names = foreach ($row in @(($line[0] | ConvertFrom-Json).$field | Where-Object { $_ })) {
    if ($field -eq 'threads') { $n = $row.from_message.subject; if ($row.count -ne 1) { $n += "*$($row.count)" }; $n; continue }
    if ($field -eq 'drafts') { $n = "$($row.from_message.subject)=$($row.from_message.body.Trim())"; $to = $row.from_message.to } else { $n = "$($row.subject)=$($row.leaves)"; $to = $row.to }
    if ($to -cne 'bo@example.test') { $n += " to $to" }; $n
  }
  return Sorted $names
}
# What each store of stores.sh has: messages, drafts and what waits to be sent, as `Names` says them. Before 0.1.3 no program lists what waits.
function Expected($store, $more = @(), $drafts = @(), $back = $false) {
  $v = $store.Substring(0, 4); $m = @('first', 'second'); if ($store -match '-kill') { $m += 'killed1', 'killed2', 'killed3', 'killed4' }
  $d = @($(if ($store -match '-log') { 'olddraft=In the log' } else { 'olddraft=Before' })); $s = @()
  if ($back) { $d += 'queued=Waits' } elseif ($v -eq 'v013') { $s = @("queued=$((Text (J $src 'leaves.txt')).Trim())") }
  return "$(Sorted ($m + $more)) | $(Sorted ($d + $drafts)) | $(Sorted $s)"
}
function Names($f) {
  $t = Subjects $f 'list' 'threads'; $d = Subjects $f 'drafts' 'drafts'; $s = ''
  if ($f.old.f -ge 17 -or (Version $f) -eq $NEW) { $s = Subjects $f 'scheduled' 'scheduled' }
  return "$t | $d | $s"
}
function Version($f) { $r = Say $f @('version'); if ($r.said -match '\b(\d+\.\d+\.\d+)\b') { $Matches[1] } else { "nothing:`n$($r.said)" } }
# The names in a copy, opened with the program that was installed, in a folder of its own. The same bytes are asked about once.
$asked = @{}
function OldNames($f, $db) {
  $wal = "$db-wal"; $key = "$(Hash $db) $(if ((Size $wal) -gt 0) { Hash $wal })"
  if (-not $asked[$key]) {
    $g = Place 'look' $f.v; Install $g; [IO.File]::Copy($db, $g.db); if ((Size $wal) -gt 0) { [IO.File]::Copy($wal, "$($g.db)-wal") }
    $asked[$key] = Names $g
  }
  return $asked[$key]
}

# ---- what the host is to count

# Gives the host a store to look at after the machine is off. $base is the one of stores.sh that it came from. $rule is `same`, or `back` when
# what waited is to be drafts, and then what is to be there besides: +message:SUBJECT and +draft:SUBJECT=TEXT. How often each command was given to this
# store comes last, from here.
function Keep($f, $label, $base, $rule = 'same', $db = '') {
  if (-not $db) { $db = $f.db }; $out = Drive 'OUT'; $sums = @()
  # SQLite would make an empty one, and say that the store is damaged.
  if (-not (There $db)) { Must "there-$label" $false "$db is not there, so nothing in it can be counted"; return }
  foreach ($file in $db, "$db-wal") {
    if ((Size $file) -le 0) { $sums += '-'; continue }
    $sum = Hash $file; $to = J $out $sum; if ((Size $to) -ne (Size $file)) { CopyFirm $file $to }; $sums += $sum
  }
  $line = "$script:case`t$label`t$($sums -join "`t")`t$base`t$rule$(Calls $db ($rule -match '^back'))`n"
  $s = New-Object IO.FileStream (J $out 'list.txt'), ([IO.FileMode]::Append); try { $b = $utf.GetBytes($line); $s.Write($b, 0, $b.Length); $s.Flush($true) } finally { $s.Close() }
}
# After a fault: what the case has left, as text. The disks are not kept, because everybody can read what is, so this is all that there is later. First each file
# with its size and its sum, which come out of the machine at once. Then the host gets each store, and says of each field that is another where it is: see
# `look` in count.py. A store of 7 GB is looked at where it is. Nothing that goes wrong here is a fault, and it has five minutes, because a slow disk takes three
# for each large file. A second copy of the large store that this case has made is read first, and noted in copies.txt with its name, size and sum: only one that is
# there is removed before the next case. See `Load`.
function Proof($name) {
  $script:case = $name
  try {
    EndAll; $clock = [Diagnostics.Stopwatch]::StartNew(); $from = [ordered]@{}
    foreach ($l in (Peek (J $w 'places.txt')) -split "`n") { $one, $data, $store = $l -split "`t"; if ($one -cne $name -or [IO.Path]::GetFileName([IO.Path]::GetDirectoryName($data)) -eq 'look') { continue }; if ($store -or -not $from[$data]) { $from[$data] = $store } }
    foreach ($data in @($from.Keys)) {
      $files = @(Get-ChildItem $data -Recurse -File -Force -ErrorAction SilentlyContinue | Sort-Object @{ Expression = { $_.Name -notmatch '\.original-[0-9a-f]{16}$' } }, FullName); $told = @(); $read = @{}
      foreach ($x in $files) {
        $sum = 'was not read, because there was no time'; if ($clock.Elapsed.TotalSeconds -lt (Cap 300)) { $sum = try { Hash $x.FullName } catch { 'cannot be read' } }
        if ($from[$data] -eq 'big' -and $x.Name -match '\.original-([0-9a-f]{16})$' -and $sum -eq (Text (J $src 'big.sum')).Trim() -and $sum.StartsWith($Matches[1]) -and (Peek (J $w 'copies.txt')) -match "(?m)^$name`tnothing`$") {
          [IO.File]::AppendAllText((J $w 'copies.txt'), "$name`t$($x.Name)`t$($x.Length)`t$sum`n", $utf); Log "SEEN $name has made a second copy, with $($x.Length) bytes and the sum ${sum}`n$($x.Name)"
        }
        $read[$x.FullName] = $sum -match '^[0-9a-f]{64}$'; $told += "$($x.Name) has $($x.Length) bytes: $sum"
      }
      Log "SEEN $name has left $($files.Count) files in`n$data`n$($told -join "`n")"
      if (-not $from[$data]) { continue }
      foreach ($x in $files | Where-Object { $read[$_.FullName] -and $_.Name -match '^mail\.db(\.(before|kept|damaged|next|original-[0-9a-f]{16}|replaced-[0-9]+))?$' }) {
        if ($x.Length -lt 1GB -and $from[$data] -ne 'big') { Keep $null 'left' $from[$data] 'look' $x.FullName }
        elseif ($x.Name -eq 'mail.db' -and (Peek (J (Drive 'OUT') 'list.txt')) -notmatch "(?m)^$name`t[^`t]+`t@SLOW:") { KeepThere @{ db = $x.FullName } 'left' 'look' }
      }
    }
  } catch { Log "SEEN what $name has left could not be told:`n$(Fault $_)" } finally { $script:case = '' }
}

# ---- where the new version is in its work, seen from the files

# In this order: the log is emptied, the second copy is made, .next is copied, changed, and done, the store gets the name .before too, that is
# noted, and .next takes the name of the store. See docs/adr/0011-updates.md, as it is in 0.1.6.
$steps = 'emptied', 'second', 'copying', 'changing', 'changed', 'named', 'noted', 'swapped'
function Step($f) {
  $db = $f.db; $s = State $f; $before = There "$db.before"; $next = Size "$db.next"
  if ($s -notmatch ' trial ') { return 'over' }
  # After the swap .before becomes .kept, and that is noted a moment later. So it is the store itself that says it.
  if ((FormatOf $db) -eq $FORMAT) { return 'swapped' }
  if ($before) { if ($s -match ' copy ') { return 'noted' }; return 'named' }
  # Its log is made empty before the change. And the change comes in .next itself before the log is emptied, so it is only done after that.
  if ($next -ge 0) { if ((Size "$db.next-wal") -gt 0) { return 'changing' }; if ((FormatOf "$db.next") -eq $FORMAT) { return 'changed' }; return 'copying' }
  if ((There "$db.original.new") -or @(Originals $f).Count -gt 0) { return 'second' }
  # A store that had no log from the start says nothing about this step.
  if ($f.log -and (Size "$db-wal") -le 0) { return 'emptied' }
  return 'before'
}
# The same for whoever waits for one of them: as little work as possible, because some are over in a few milliseconds.
# KillAt runs these, and $f is the one that it has.
function Sign($step) {
  switch ($step) {
    'emptied' { return { (Size "$($f.db)-wal") -le 0 -and -not (There "$($f.db).original.new") } }
    'second' { return { (Size "$($f.db).original.new") -gt 0 } }
    'copying' { return { (Size "$($f.db).next") -gt 0 } }
    'changing' { return { (Size "$($f.db).next-wal") -gt 0 } }
    'changed' { return { (FormatOf "$($f.db).next") -eq $FORMAT -and (Size "$($f.db).next-wal") -le 0 } }
    'named' { return { There "$($f.db).before" } }
    'noted' { return { (There "$($f.db).before") -and (Peek $f.state) -match '(?m)^copy ' } }
    'swapped' { return { -not (There "$($f.db).next") -and ((There "$($f.db).before") -or (There "$($f.db).kept")) -and (FormatOf $f.db) -eq $FORMAT -and (Peek $f.state) -match '(?m)^trial ' } }
  }
  throw "no such step: $step"
}
# What another program can hold to make the new version wait for a second at this step, and when it has to begin. It tries again five times then.
function Holder($f, $step) {
  switch ($step) {
    'changed' { return @{ when = (Sign 'copying'); file = $f.db } }
    'named' { return @{ when = (Sign 'changed'); file = $f.state } }
    'noted' { return @{ when = (Sign 'named'); file = $f.db } }
    # Nothing is written there between the note and the end of the trial, so the swap itself is not stopped.
    'swapped' { return @{ when = (Sign 'noted'); file = $f.state } }
  }
}
# Starts the installed program, waits until $sign says that the new version is at the right place, and ends both there after $late ms, or does
# $then instead. With $holder another program holds a file meanwhile. Says whether the update was ended there: the sign was seen, and the
# installed program still ran. An update that takes longer is not decided, and ends the case, but not with $slow: the large store can take all of the
# time on a slow disk. GUEST_MISS is for the rehearsal, and makes every one of them come when the update has ended by itself.
# What an update said that ended by itself is in $script:heard after it, because it can be the only place where the reason is.
function KillAt($f, $sign, $seconds, $late = 0, $holder = $null, $then = $null, $slow = $false) {
  $p = Launch $f.exe @('--store', $f.db, 'update', 'try'); [void]$p.x.Handle; $inner = $null; $seen = $false; $held = $null; $script:heard = $null
  $clock = [Diagnostics.Stopwatch]::StartNew(); $most = (Cap $seconds) * 1000
  try {
    while (-not $seen -and $clock.ElapsedMilliseconds -lt $most -and -not $p.x.HasExited) {
      if (-not $inner) { $inner = Inner $p.x }
      if ($holder -and -not $held -and (& $holder.when)) { try { $held = Hold $holder.file } catch { } }
      $seen = [bool](& $sign); if (-not $seen) { [Threading.Thread]::SpinWait(5000) }
    }
    if ($seen -and -not $inner) { $inner = Inner $p.x }
    if ($seen -and $late -gt 0) { [Threading.Thread]::Sleep($late) }
    if ($seen -and $then) { & $then }
    if ($seen -and $env:GUEST_MISS) { [void]$p.x.WaitForExit(20000) }
    $ended = $p.x.HasExited; Strike $p.x $inner
    if ($ended -and $p.o.Wait(20000) -and $p.e.Wait(20000)) { $script:heard = @{ code = $p.x.ExitCode; said = ($p.o.Result + $p.e.Result).Trim() } }
    if (-not $seen -and -not $ended) {
      $why = "the update did not end or get to the step in $($most / 1000) s, and that can be the machine or the program:`n$(Tale $f)"
      if ($slow) { Log "   $why" } else { Undecided 'answers' $why }
    }
  } finally { LetGo $held }
  return $seen -and -not $ended
}
# Starts the installed program and ends both after so many ms. Says whether there was an update to end: the program ran, it had written down that
# the new version is started, and the trial was not over. Before that nothing of the update has been done, so to end it there shows nothing.
# GUEST_LATE is for the rehearsal, and makes every one of them too late, or too early when it is less than 0. With GUEST_SOON each comes when the new version has
# just been started.
function KillAfter($f, $ms) {
  $p = Launch $f.exe @('--store', $f.db, 'update', 'try'); [void]$p.x.Handle; $inner = $null; $clock = [Diagnostics.Stopwatch]::StartNew()
  $ms += [int]$env:GUEST_LATE
  if ($env:GUEST_SOON) { $ms = 0 }
  while ($clock.ElapsedMilliseconds -lt $ms -and -not $p.x.HasExited) { if (-not $inner) { $inner = Inner $p.x }; [Threading.Thread]::Sleep(1) }
  if ($env:GUEST_SOON) { while (-not $p.x.HasExited -and (State $f) -notmatch ' trial 1 ') { [Threading.Thread]::Sleep(1) } }
  $ran = -not $p.x.HasExited; Strike $p.x $inner
  return $ran -and (State $f) -match ' trial 1 '
}
# An update that nothing disturbs, to learn how long it takes and what the store is when its log has been emptied.
function Undisturbed($f, $store) {
  Fill $f $store; Choose $f; $clock = [Diagnostics.Stopwatch]::StartNew(); $r = Say $f @('update', 'try') 300; $ms = $clock.ElapsedMilliseconds
  $o = @(Originals $f); $good = (IsNew $f) -and $o.Count -eq 1 -and (FormatOf $f.db) -eq $FORMAT
  Must 'undisturbed' $good "$($r.said)`n$(Tale $f)"; if (-not $good) { return $null }
  $sum = Hash $o[0]; Must 'undisturbed' ($sum -eq (Hash "$($f.db).kept") -and $o[0].EndsWith($sum.Substring(0, 16))) "the two copies are not the same:`n$(Tale $f)"
  # What it was made from is on the stick. With a log beside it that file is not the whole store, so then all that is in the copy is counted.
  if (There (J $src "$store.wal")) { Keep $f 'undisturbed' $store 'same' $o[0] }
  else { Must 'undisturbed' ($sum -eq (Hash (J $src "$store.db"))) "the copy is not what the store was:`n$(Tale $f)" }
  Must 'undisturbed' ((OldNames $f $o[0]) -ceq (Expected $store)) "the copy has other mail than the store had:`n$(OldNames $f $o[0])"
  return @{ sum = $sum; ms = $ms }
}
