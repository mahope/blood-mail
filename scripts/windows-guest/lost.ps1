# Runs ONLY inside the disposable VM (computer name DISPOSABLE), as the ordinary user, with invented mail and no network.
# The trial of 0.1.4 fails under each of the four programs that can be installed, and the store is held or cannot be read then.
# Twelve cases. Each runs in a process of its own with a time of its own, and what is reached is on the disk before a case begins. So a
# machine that stands still can be started again, and goes on. A case that it stood still in is tried once more, and then never again.
param([int]$Case = 0, [int]$Turn = 0)
$ErrorActionPreference = 'Continue'
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { Write-Host 'Wrong machine, stopping.'; exit 1 }
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = "$env:USERPROFILE\bm6"
if (-not (Test-Path $w)) { New-Item -ItemType Directory $w | Out-Null }
$log = "$w\result-lost.txt"
$utf = New-Object Text.UTF8Encoding $false
$script:bad = 0
# Each line goes out of the machine at once, by the first serial port. What is on the disks can be gone when the machine is cut off.
function Tell($t) {
  $p = $null
  try { $p = New-Object IO.Ports.SerialPort 'COM1', 115200; $p.WriteTimeout = 3000; $p.Encoding = $utf; $p.Open(); $p.Write("$t`n"); for ($i = 0; $i -lt 300 -and $p.BytesToWrite -gt 0; $i++) { Start-Sleep -Milliseconds 10 } } catch { } finally { if ($p) { $p.Dispose() } }
}
function Log($t) { $l = "$(Get-Date -Format HH:mm:ss) $($t -replace '\s+', ' ')"; Write-Host $l; Tell $l; [IO.File]::AppendAllText($log, "$l`r`n", $utf); Copy-Item $log "$src\result-lost.txt" -Force -ErrorAction SilentlyContinue }
function Check($what, $ok, $more = '') { if ($ok) { Log "RESULT PASSED $what" } else { $script:bad++; Log "RESULT FAILED $what. $more" } }
. "$src\common.ps1"
function Run($exe, $list, $seconds = 90) {
  $i = New-Object Diagnostics.ProcessStartInfo $exe
  $i.Arguments = ($list | ForEach-Object { '"' + $_ + '"' }) -join ' '
  $i.UseShellExecute = $false; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true; $i.CreateNoWindow = $true
  $i.StandardOutputEncoding = $utf; $i.StandardErrorEncoding = $utf
  $x = [Diagnostics.Process]::Start($i); $o = $x.StandardOutput.ReadToEndAsync(); $e = $x.StandardError.ReadToEndAsync()
  if (-not $x.WaitForExit($seconds * 1000)) { $x.Kill(); return @{ code = 'TIMEOUT'; said = '' } }
  # A program that it started can still have the other end, and then there would be no end to this.
  if (-not ($o.Wait(20000) -and $e.Wait(20000))) { return @{ code = 'TIMEOUT'; said = '' } }
  return @{ code = $x.ExitCode; said = ($o.Result + $e.Result).Trim() }
}
function Mail($dir, $list) { $r = Run "$dir\mail.exe" (@('--store', "$dir\data\mail.db") + $list); $t = $r.said -replace '\s+', ' '; Log "   mail $($list -join ' ') -> $($r.code): $($t.Substring(0, [Math]::Min(300, $t.Length)))"; return $r }
function Letter($name) {
  $f = "$w\$name.eml"
  [IO.File]::WriteAllText($f, "From: Bo <bo@example.test>`r`nTo: me@example.test`r`nSubject: $name`r`nDate: Tue, 1 Dec 2026 10:00:00 +0100`r`nMessage-ID: <$name@example.test>`r`n`r`nHello from $name.`r`n", $utf)
  return $f
}
# What the version in use writes itself when it has fetched and approved another. There is no network here, so this script does it.
function Choose($dir, $now, $format, $before) { [IO.File]::WriteAllText("$dir\versions\state", "mail versions 1`nnow $now`nbefore $format $before`ntrial 0 mail`nend`n", $utf) }
function Install($dir, $v) { New-Item -ItemType Directory $dir, "$dir\data" | Out-Null; Copy-Item "$src\$v\*" $dir -Recurse }
function Versions($dir) { [void](Mail $dir @('update', '--check')); if (-not (Test-Path "$dir\versions")) { New-Item -ItemType Directory "$dir\versions" | Out-Null; Shut "$dir\versions"; Log '   the folder for versions was made by this script' } }
function Files($dir) { (Get-ChildItem "$dir\data" -Force | Sort-Object Name | ForEach-Object { "$($_.Name)=$($_.Length)" }) -join ' ' }
function Put($dir, $from, $version) { Copy-Item "$src\$from" "$dir\versions\$version" -Recurse; Shut "$dir\versions\$version" }
function Version($dir) { (Mail $dir @('version')).said }
# How a file begins, or nothing. Each log begins in its own way, so this tells one from another.
function Head($f) { try { $s = [IO.File]::Open($f, 'Open', 'Read', 'ReadWrite, Delete'); try { $b = New-Object byte[] 32; $n = $s.Read($b, 0, 32); [BitConverter]::ToString($b, 0, $n) } finally { $s.Close() } } catch { '' } }
# Is on the disk itself when it comes back, not only in the memory of Windows.
function Keep($f, $t) { $b = $utf.GetBytes("$t"); $s = New-Object IO.FileStream $f, ([IO.FileMode]::Create), ([IO.FileAccess]::Write), ([IO.FileShare]::Read), 4096, ([IO.FileOptions]::WriteThrough); try { $s.Write($b, 0, $b.Length); $s.Flush($true) } finally { $s.Close() } }

# The old programs need the runtime of Visual C++, which this Windows does not have. It is found by the path, so no folder of a program gets a file more.
$env:PATH = "$src\vc;$env:PATH"
$old = @(@{ v = 'v010'; n = '0\.1\.0'; f = 14 }, @{ v = 'v011'; n = '0\.1\.1'; f = 15 }, @{ v = 'v012'; n = '0\.1\.2'; f = 15 }, @{ v = 'v013'; n = '0\.1\.3'; f = 17 })
$cases = @(foreach ($o in $old) { foreach ($how in 'log', 'unreadable', 'late') { @{ o = $o; how = $how; name = "$($o.v) $how" } } })

function Lost($o, $how, $f) {
  $name = "only$($o.v)$how"; $db = "$f\data\mail.db"; $said = switch ($how) { 'log' { 'another program has the log' } 'unreadable' { 'nothing can read the store when 0.1.4 begins once more' } 'late' { 'nothing can read the store after its last start' } }
  Log "=== LAUNCHER $($o.v): the trial of 0.1.4 fails after it changed the store, and $said"
  Install $f $o.v; [void](Mail $f @('import', '--account', 'work', '--address', 'me@example.test', (Letter $name))); [void](Mail $f @('list')); Versions $f; Put $f 'v014' '0.1.4'
  EndMail $null
  # 0.1.0 and 0.1.1 leave the mail in the log when they end, so the log is a part of the store.
  $one = "$f\first"; New-Item -ItemType Directory $one | Out-Null
  foreach ($e in '', '-wal') { if (Test-Path "$db$e") { Copy-Item "$db$e" $one } }
  Log "   before the update: $(Files $f)"
  function Fill($dir) {
    for ($i = 0; $i -lt 10; $i++) { try { Get-ChildItem "$dir\data" -Filter 'mail.db*' -File | Remove-Item -Force -ErrorAction Stop; Copy-Item "$one\*" "$dir\data" -ErrorAction Stop; return } catch { Start-Sleep -Milliseconds 300 } }
    throw "$dir\data could not be put back as it was"
  }

  # 0.1.4 moves the log into the store before it copies it, so the copy is not the file from before. An update that goes well says what it has to be.
  $g = "$f-ref"; Install $g $o.v; Versions $g; Put $g 'v014' '0.1.4'; Fill $g; Choose $g '0.1.4' $o.f ''
  $r = Mail $g @('list'); $copy = @(Get-ChildItem "$g\data" -File | Where-Object { $_.Name -match '^mail\.db\.original-[0-9a-f]{16}$' })
  if ($r.said -notmatch $name -or (State $g) -match 'trial|bad' -or $copy.Count -ne 1) { Check "an update from $($o.v) that nothing disturbs goes well, $how" $false "$($r.said) $(State $g) $(Files $g)"; return }
  $sum = (Hash $copy[0].FullName)
  $h = "$f-look"; Install $h $o.v; Copy-Item $copy[0].FullName "$h\data\mail.db"; $r = Mail $h @('list')
  Check "the second copy of an update that goes well has the mail, opened with $($o.v), $how" ($r.said -match $name) $r.said
  EndMail $null

  # Whether the installed program finds no mail when the log lies beside the copy. $m is for a folder of its own.
  function Spoils($m) {
    if (-not (Test-Path "$db-wal") -or (Get-Item "$db-wal").Length -eq 0) { return $false }
    $p = "$f-spoils$m"; Install $p $o.v; Copy-Item $copy[0].FullName "$p\data\mail.db"; Copy-Item "$db-wal" "$p\data\mail.db-wal"
    $r = Mail $p @('list'); EndMail $null; $script:answer = "$($r.code): $($r.said)"
    return ($r.code -ne 'TIMEOUT' -and $r.said -notmatch $name)
  }

  # Nothing can be written with this name, so 0.1.4 cannot end its trial after it has changed the store.
  New-Item -ItemType Directory "$db.kept.from" | Out-Null; [IO.File]::WriteAllText("$db.kept.from\x", 'x')
  $hold = $null; $met = $false; $stop = (Get-Date).AddMinutes(3)
  for ($n = 0; $n -lt 60 -and -not $met -and (Get-Date) -lt $stop; $n++) {
    Fill $f; Choose $f '0.1.4' $o.f ''
    $x = Start-Process "$f\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$f\lost.txt"
    # It is killed a moment after it has noted that there is a copy, so while it changes the store.
    [void](KillAt $x { (Peek "$f\versions\state") -match '(?m)^copy ' } 30 ($n % 40))
    $s = State $f; $long = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }; $other = (Hash $db) -ne $sum
    $met = $s -match 'trial 1' -and $s -match '/ copy ' -and ($long -gt 0 -or $other)
  }
  # That is about the time of the kill, and says nothing about the program.
  if (-not $met) { Unsure "a trial that fails, with $($o.v), $how" "it was killed $n times, and never after it had begun to change the store. $(State $f)"; return }
  Log "   killed $n times until it was on trial with a store that is being changed, with $long bytes in the log: $(State $f)"
  # The lock of a program that was killed can be there for a moment, and then the next one cannot say what the store is.
  Start-Sleep 2
  $t = [IO.File]::ReadAllText("$f\versions\state")
  if ($how -eq 'log') {
    # The danger is a log that spoils the copy when it lies beside it. When the kill left none, 0.1.4 makes one: it writes in the changed store, and is killed at that. Each try has mail of its own, because mail that is there already is not written again.
    $stop = (Get-Date).AddMinutes(2); $can = $false
    for ($m = 1; $m -le 20 -and (Get-Date) -lt $stop; $m++) {
      $can = Spoils $m; if ($can) { break }
      $i = "$f-more$m"; Install $i 'v014'; Copy-Item $db "$i\data\mail.db"; $more = @(foreach ($j in 1..6) { $l = Letter "more$m-$j"; [IO.File]::AppendAllText($l, (("word" + "x" * 60 + "`r`n") * 20000), $utf); "`"$l`"" }) -join ' '
      $x = Start-Process "$i\mail.exe" -ArgumentList "--store `"$i\data\mail.db`" import --account more --address more@example.test $more" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$i\more.txt"
      [void](KillAt $x { (Test-Path "$i\data\mail.db-wal") -and (Get-Item "$i\data\mail.db-wal").Length -gt 100000 } 30 ($m * 10))
      if ((Test-Path "$i\data\mail.db-wal") -and (Get-Item "$i\data\mail.db-wal").Length -gt 0) { Copy-Item "$i\data\mail.db-wal" "$db-wal" -Force; Copy-Item "$i\data\mail.db" $db -Force }
    }
    $long = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }
    if (-not $can) { Unsure "the log, with $($o.v)" "in $($m - 1) tries there was none that would spoil the copy. $(Files $f)"; return }
    Log "   the log would spoil the copy: $long bytes, made by 0.1.4 $($m - 1) times. The installed program says then: $($script:answer)"
    # As after a second start that was killed too. The installed program puts the copy back now, and another program looks at the log: others can read and write it, but not remove it.
    [IO.File]::WriteAllText("$f\versions\state", $t.Replace('trial 1 ', 'trial 2 '), $utf)
    $head = Head "$db-wal"; if (-not $head) { Unsure "the log, with $($o.v)" 'it could not be read'; return }
    $hold = [IO.File]::Open("$db-wal", 'Open', 'ReadWrite', 'ReadWrite')
  } else {
    $junk = New-Object byte[] 16384; for ($i = 0; $i -lt $junk.Length; $i++) { $junk[$i] = 90 }
    $s = [IO.File]::Open($db, 'Open', 'Write', 'None'); $s.Write($junk, 0, $junk.Length); $s.Close()
    foreach ($e in '-wal', '-shm') { if (Test-Path "$db$e") { Remove-Item "$db$e" -Force -ErrorAction Stop } }
    $spoiled = (Hash $db); $first = Files $f
    if ($how -eq 'late') { [IO.File]::WriteAllText("$f\versions\state", $t.Replace('trial 1 ', 'trial 2 '), $utf) }
  }
  try {
    $all = $true; $told = ''
    for ($n = 1; $n -le 5; $n++) {
      $r = Mail $f @('list'); $told += $r.said; $got = @(Get-ChildItem "$f\data" -Filter 'mail.db.original-*' -File | Where-Object { (Hash $_.FullName) -eq $sum }).Count
      Log "   start $n`: whole second copies=$got, log=$(if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 'none' }), mail=$($r.said -match $name), $(State $f)"
      if ($got -lt 1) { $all = $false }
      # Which way the installed program went. Only the first one is the danger that is meant here, and it is not a fault of 0.1.4 that the others happen.
      if ($how -eq 'log' -and $n -eq 1) {
        $long = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }
        if (Test-Path "$db.before") { $way = "NOT COVERED: it did not put the copy back while the log was held" }
        elseif ((Head "$db-wal") -ne $head) { $way = "NOT COVERED: it put the copy back, and the log of the other store is empty, gone or made anew" }
        else { $way = "RISK SEEN: it put the copy back beside the log of the other store" }
        Log "$way, with $($o.v). Mail is shown=$($r.said -match $name), log=$long bytes, $(State $f)"
      }
    }
    if ($how -eq 'log' -and (State $f) -match '/ restore ') {
      # It waits for the other program. What it does when that one lets go belongs to this too.
      $hold.Close(); $hold = $null; $r = Mail $f @('list')
      Log "   the log is let go of: mail=$($r.said -match $name), $(Files $f), $(State $f)"
      if ((State $f) -match '/ restore ') { Unsure "the copy, with $($o.v)" "it was never put back, not even when nobody had the log. $(State $f)" }
      if (@(Get-ChildItem "$f\data" -Filter 'mail.db.original-*' -File | Where-Object { (Hash $_.FullName) -eq $sum }).Count -lt 1) { $all = $false }
    }
    Check "a whole copy of the first store is there after each of five starts of $($o.v), $how" $all (Files $f)
    if ($how -eq 'unreadable') {
      Check "0.1.4 says that it cannot read the mail and has put nothing in its place, under $($o.v)" ($told -match 'cannot read your mail, and has put nothing in its place') $told
      Check "0.1.4 leaves a store that cannot be read and its copy alone, and $($o.v) puts nothing over it" ((Hash $db) -eq $spoiled -and (Hash "$db.before") -eq $sum -and -not (Test-Path "$db.damaged")) "$first then $(Files $f) $(State $f)"
    }
    if ($how -eq 'late') {
      # The installed program is older than this rule. Nothing may be gone after it.
      Check "$($o.v) puts the copy in its place by itself then, and the store that cannot be read is whole beside it" ($r.said -match $name -and (Hash "$db.damaged") -eq $spoiled) "$first then $(Files $f) $(State $f)"
    }
    Check "0.1.4 did fail with $($o.v), $how" ((State $f) -match 'bad 0\.1\.4') (State $f)
  } finally { if ($hold) { $hold.Close() } }
  # By hand, as the notes say it.
  EndMail $null
  $whole = @(Get-ChildItem "$f\data" -Filter 'mail.db.original-*' -File | Where-Object { (Hash $_.FullName) -eq $sum })
  if ($whole.Count -lt 1) { Check "there is a second copy to put back by hand with $($o.v), $how" $false (Files $f); return }
  New-Item -ItemType Directory "$f\away" | Out-Null
  foreach ($e in '', '-wal') { if (Test-Path "$db$e") { Move-Item "$db$e" "$f\away" -ErrorAction Stop } }
  Copy-Item $whole[0].FullName $db
  $r = Mail $f @('list'); $v = Version $f; Check "the second copy is put back by hand, and $($o.v) has the mail, $how" ($v -match $o.n -and $r.said -match $name) "$v $($r.said) $(State $f)"
}

# One case, in a process of its own. It says at the end that it got there. When it did not, the one that started it says so.
if ($Case -gt 0) {
  $c = $cases[$Case - 1]
  try { Lost $c.o $c.how "$w\c$Case-$Turn"; Log "CASE $Case $($c.name) ENDED, $script:bad failed" } catch { Log "RESULT UNDECIDED case $Case $($c.name), a fault in the script: $_ $($_.ScriptStackTrace)" }
  EndMail $null; exit
}

Watch 66
# Says every five seconds that Windows is alive, by the second serial port. The host looks at that.
Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}\beat.ps1" {1}' -f $src.TrimEnd('\'), $PID) -WindowStyle Hidden
try {
  $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
  Log "=== LOST, Windows started $($boot.ToString('HH:mm:ss')), network adapters=$(@(Get-NetAdapter -ErrorAction SilentlyContinue).Count), processor=$env:PROCESSOR_ARCHITECTURE"
  for ($i = 1; $i -le $cases.Count; $i++) {
    $name = "$i $($cases[$i - 1].name)"; $mark = "$w\turn$i"
    # How often this case was begun. 9 is for one that is over.
    $t = 0; if (Test-Path $mark) { [void][int]::TryParse((Peek $mark), [ref]$t) }
    if ($t -eq 9) { continue }
    if ($t -ge 2) { Unsure "case $name" 'the machine stood still or was cut off in it two times, so it is not tried again'; Keep $mark 9; continue }
    if ($t -eq 1) { Log "SEEN the machine was cut off in case $name. It is tried once more" }
    Keep $mark ($t + 1); Log "CASE $name BEGINS, turn $($t + 1)"
    $x = Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}\lost.ps1" -Case {1} -Turn {2}' -f $src.TrimEnd('\'), $i, ($t + 1)) -PassThru -WindowStyle Hidden
    [void]$x.Handle
    if (-not $x.WaitForExit(8 * 60000)) { try { $x.Kill(); [void]$x.WaitForExit(10000) } catch { }; EndMail $null; Unsure "case $name" 'it was not done after 8 minutes, and was ended' }
    elseif ((Peek $log) -notmatch "CASE $name ENDED" -and (Peek $log) -notmatch "UNDECIDED case $name") { Unsure "case $name" "its process ended with $($x.ExitCode), and did not say how it went" }
    Keep $mark 9
  }
  Log 'ALL CASES DONE'
} catch { Log "RESULT UNDECIDED, a fault in the script: $_ $($_.ScriptStackTrace)" }
Off
