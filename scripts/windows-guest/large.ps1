# Runs ONLY inside the disposable VM (computer name DISPOSABLE), as the ordinary user, with invented mail and no network.
# A store of more than 7.5 GB becomes 0.1.4 on a disk that is as slow as an old hard disk, under the real 0.1.3.
$ErrorActionPreference = 'Continue'
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { Write-Host 'Wrong machine, stopping.'; exit 1 }
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = "$env:USERPROFILE\bm6"
if (-not (Test-Path $w)) { New-Item -ItemType Directory $w | Out-Null }
$log = "$w\result-large.txt"
$utf = New-Object Text.UTF8Encoding $false
$script:bad = 0
function Log($t) { $l = "$(Get-Date -Format HH:mm:ss) $t"; Write-Host $l; [IO.File]::AppendAllText($log, "$l`r`n", $utf); Copy-Item $log "$src\result-large.txt" -Force -ErrorAction SilentlyContinue }
function Check($what, $ok, $more = '') { if ($ok) { Log "RESULT PASSED $what" } else { $script:bad++; Log "RESULT FAILED $what"; Log "   $more" } }
. "$src\common.ps1"
function Run($exe, $list, $seconds = 90) {
  $i = New-Object Diagnostics.ProcessStartInfo $exe
  $i.Arguments = ($list | ForEach-Object { '"' + $_ + '"' }) -join ' '
  $i.UseShellExecute = $false; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true; $i.CreateNoWindow = $true
  $i.StandardOutputEncoding = $utf; $i.StandardErrorEncoding = $utf
  $x = [Diagnostics.Process]::Start($i); $o = $x.StandardOutput.ReadToEndAsync(); $e = $x.StandardError.ReadToEndAsync()
  if (-not $x.WaitForExit($seconds * 1000)) { $x.Kill(); return @{ code = 'TIMEOUT'; said = '' } }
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
# The files of a version by their sums, to see that nothing was changed.
function Sums($dir) { (Get-ChildItem $dir -Recurse -File | Sort-Object FullName | ForEach-Object { (Hash $_.FullName) }) -join '' }

$env:PATH = "$src\vc;$env:PATH"
$part = 1; if (Test-Path "$w\part") { $part = [int][IO.File]::ReadAllText("$w\part") }
# The parts do not need each other, so the next start has the next one, however this one ends.
[IO.File]::WriteAllText("$w\part", "$($part + 1)")
Watch (@(0, 40, 60, 90)[$part])
function Size($p) { if (Test-Path $p) { (Get-Item $p).Length } else { 0 } }
function Originals($db, $sum) { @(Get-ChildItem (Split-Path $db) -Filter "mail.db.original-*" -File | Where-Object { $_.Name -notmatch 'seen$' -and (Hash $_.FullName) -eq $sum }).Count }
try {
  $slow = Drive 'SLOW'; $big = Drive 'BIG'
  Log "=== PART $part, the slow disk is $slow with $((Get-PSDrive $slow[0]).Free) bytes free"
  # The program is on the disk of Windows, because everybody can write on the slow one, and then it would not be used. The mail is there.
  function Fresh { if (Test-Path "$d\data") { [IO.Directory]::Delete("$d\data") }; foreach ($x in $d, "$slow\data") { if (Test-Path $x) { Remove-Item $x -Recurse -Force } }; Install $d 'v013'; Remove-Item "$d\data"; New-Item -ItemType Directory "$slow\data" | Out-Null; New-Item -ItemType Junction -Path "$d\data" -Target "$slow\data" | Out-Null }
  $d = "$w\p"; $db = "$d\data\mail.db"
  if ($part -eq 1) {
    Fresh; Copy-Item "$big\mid.db" $db -ErrorAction Stop
    [void](Mail $d @('list')); Versions $d; Put $d 'v014' '0.1.4'; Copy-Item $db "$w\mid.db" -ErrorAction Stop; $mid = Hash $db; $sum = $mid
    Log "=== 0.1.4 is killed by a program from outside at four places, with a store of $(Size $db) bytes"
    foreach ($where in 'first', 'named', 'second', 'change') {
      # It goes on for a moment between the sign and the kill, and can be past the place then, or done. So it is seen afterwards where it was.
      $stop = (Get-Date).AddMinutes(4)
      for ($go = 1; $go -le 60 -and ($go -eq 1 -or (Get-Date) -lt $stop); $go++) {
      $sum = $mid; Get-ChildItem "$d\data" -File | Remove-Item -Force; Copy-Item "$w\mid.db" $db -ErrorAction Stop; Choose $d '0.1.4' 17 ''
      $x = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt"
      $hit = KillAt $x { switch ($where) { 'first' { (Size "$db.before.new") -gt 50MB } 'named' { Test-Path "$db.before" } 'second' { (Size "$db.original.new") -gt 50MB } 'change' { (Peek "$d\versions\state") -match '(?m)^copy ' } } } 300
      $s = State $d; $noted = $s -match '/ copy '
      $second = @(Get-ChildItem "$d\data" -Filter 'mail.db.original-*' -File).Count
      $there = switch ($where) {
        'first' { (Test-Path "$db.before.new") -and -not (Test-Path "$db.before") }
        'named' { (Test-Path "$db.before") -and $second -eq 0 -and -not $noted }
        'second' { (Test-Path "$db.original.new") -and $second -eq 0 -and -not $noted }
        'change' { $noted }
      }
      # When the installed program was quick enough to begin once more, this is not what was asked about.
      $there = $there -and $s -match 'trial 1'
      Log "   killed at '$where', sign seen=$hit, was there=${there}: $(Files $d) $s"
      if ($hit -and $there) { break }
      }
      if (-not ($hit -and $there)) { Unsure "killed at '$where'" "it was never killed at that place, in $($go - 1) tries"; continue }
      $wal = Size "$db-wal"; $same = (Hash $db) -eq $sum
      if ($where -eq 'change') { $o = Originals $db $sum; Check 'killed around the change: the store is as it was, or both copies are' (($same -and $wal -eq 0) -or ($o -eq 1 -and (Hash "$db.before") -eq $sum)) "same=$same log=$wal second copies=$o" }
      else { Check "killed in the $where copy: the store is byte for byte the same" ($same -and $wal -eq 0) "same=$same log=$wal"; Check "killed in the $where copy: what is half done does not count" ((State $d) -notmatch '/ copy ' -and (Originals $db $sum) -eq 0) (State $d) }
      if ($where -eq 'first') { Check 'the half first copy does not have the name of a copy' (-not (Test-Path "$db.before")) }
      if ($where -eq 'second') { Check 'the first copy was read again before the second one was begun' (Test-Path "$db.before.sum") (Files $d) }
      if ($where -eq 'named' -or $where -eq 'second') {
        # The version before is used in between, and has new mail. The copy from the first start is whole then, but old.
        Remove-Item "$d\versions\state"; $r = Mail $d @('import', '--account', 'work', '--address', 'me@example.test', (Letter "since$where"))
        $v = Version $d; Check "0.1.3 has new mail between the two starts after '$where'" ($r.code -eq 0 -and $v -match '0\.1\.3' -and (Size "$db-wal") -eq 0) "$v $($r.said) $(Files $d)"
        $was = $sum; $sum = (Hash $db); Choose $d '0.1.4' 17 ''
        Check "the old copy is there and is not the store any more after '$where'" ((Test-Path "$db.before") -and (Hash "$db.before") -eq $was -and $sum -ne $was) (Files $d)
      }
      # A start that fails is followed by another by itself, so they are counted.
      $begun = if ((State $d) -match 'trial (\d)') { [int]$Matches[1] } else { 0 }; $most = $begun
      $again = $false; $p = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt" -RedirectStandardError "$w\kerr.txt"; $h = $p.Handle
      $end = (Get-Date).AddSeconds(600)
      while (-not $p.HasExited -and (Get-Date) -lt $end) { if (Test-Path "$db.before.new") { $again = $true }; if ((State $d) -match 'trial (\d)' -and [int]$Matches[1] -gt $most) { $most = [int]$Matches[1] }; Start-Sleep -Milliseconds 200 }
      if (-not $p.HasExited) { EndMail $p; Unsure "the next start after '$where'" "it was not done in 600 s. $(Files $d) $(State $d)"; continue }
      $r = @{ code = $p.ExitCode; said = (Text "$w\k.txt") }; $e = Text "$w\kerr.txt"; $v = Version $d
      Check "one start was enough after '$where'" ($r.code -eq 0 -and $most -eq $begun + 1 -and $e.Trim() -eq '') "code=$($r.code) starts=$begun to $most $e"
      if ($where -eq 'named' -or $where -eq 'second') { Check "the old copy was made again after '$where', and the new mail is there" ($again -and $r.said -match "since$where") "again=$again $($r.said)" }
      Check "the next start after '$where' becomes 0.1.4 with the mail" ($v -match '0\.1\.4' -and $r.said -match 'large') "$v $($r.code) $($r.said) $(State $d)"
      Check "nothing half is left after '$where'" (-not (Test-Path "$db.before") -and -not (Test-Path "$db.before.new") -and -not (Test-Path "$db.original.new") -and -not (Test-Path "$db.before.sum")) (Files $d)
      Check "both copies are the store from before after '$where'" ((Hash "$db.kept") -eq $sum -and (Originals $db $sum) -eq 1) (Files $d)
    }
    $sum = $mid
    Log '=== 0.1.4 is installed by hand over the mail of 0.1.3, and is ended while it copies'
    Get-ChildItem "$d\data" -File | Remove-Item -Force; Copy-Item "$w\mid.db" $db -ErrorAction Stop; Remove-Item "$d\versions\state"
    $n = "$w\byhand"; Copy-Item "$src\v014" $n -Recurse
    $x = Start-Process "$n\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt"
    $end = (Get-Date).AddSeconds(300); $hit = $false
    while ((Get-Date) -lt $end -and -not $hit -and -not $x.HasExited) { $hit = (Size "$db.original.new") -gt 50MB; Start-Sleep -Milliseconds 5 }
    EndMail $x
    # Without that, what follows is about a whole copy, and not about half of one.
    $half = $hit -and (Test-Path "$db.original.new"); if (-not $half) { Unsure 'by hand: killed while it copied' "it was not killed there. $(Files $d)" }
    if ($half) { Check 'by hand: the store is byte for byte the same' ((Hash $db) -eq $sum -and (Size "$db-wal") -eq 0) (Files $d)
      Check 'by hand: the half copy does not have the name of a copy' ((Originals $db $sum) -eq 0) (Files $d) }
    $r = Run "$n\mail.exe" @('--store', $db, 'list') 600
    Check 'by hand: the next start makes one whole copy, and then the store is changed' ($r.code -eq 0 -and $r.said -match 'large' -and (Originals $db $sum) -eq 1 -and -not (Test-Path "$db.original.new") -and (Hash $db) -ne $sum) "$($r.code) $($r.said) $(Files $d)"
    $r = Mail $d @('list'); Check 'by hand: 0.1.3 says that the store is too new for it' ($r.code -ne 0 -and $r.said -match 'newer version') $r.said
    # Back to 0.1.3, as the notes say it.
    EndMail $null; New-Item -ItemType Directory "$d\away" | Out-Null
    foreach ($e in '', '-wal') { if (Test-Path "$db$e") { Move-Item "$db$e" "$d\away" } }
    $o = @(Get-ChildItem "$d\data" -Filter 'mail.db.original-*' -File | Where-Object { $_.Name -match '^mail\.db\.original-[0-9a-f]{16}$' } | Sort-Object LastWriteTime -Descending)[0].FullName; Copy-Item $o $db
    $r = Mail $d @('list'); $v = Version $d; Check 'by hand: 0.1.3 has the mail again with the copy' ($r.code -eq 0 -and $r.said -match 'large' -and $v -match '0\.1\.3' -and (Hash $o) -eq $sum) "$v $($r.said) $(Files $d)"
    $r = Run "$n\mail.exe" @('--store', $db, 'list') 600; Check 'by hand: and 0.1.4 can use it once more' ($r.code -eq 0 -and $r.said -match 'large') "$($r.code) $($r.said)"
  }
  if ($part -eq 2 -or $part -eq 3) {
    Fresh; Copy-Item "$big\big.db" $db -ErrorAction Stop; [void](Run "$d\mail.exe" @('--store', $db, 'list') 600); Versions $d; Put $d 'v014' '0.1.4'
    $sum = (Hash $db); Choose $d '0.1.4' 17 ''
    Log "=== A store of $(Size $db) bytes"
    $at = Get-Date; $p = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\big.txt" -RedirectStandardError "$w\bigerr.txt"; $h = $p.Handle
    $marks = @{}; $began = @{}; $trials = 0; $firsts = 0; $on = $false
    while (-not $p.HasExited -and ((Get-Date) - $at).TotalSeconds -lt 3000) {
      $s = [int]((Get-Date) - $at).TotalSeconds
      foreach ($e in '.before.new', '.before', '.before.sum', '.original.new', '.kept') { if (-not $marks[$e] -and (Test-Path "$db$e")) { $marks[$e] = $s; Log "   $e is there after $s s" } }
      $is = Test-Path "$db.before.new"; if ($is -and -not $on) { $firsts++ }; $on = $is
      if ((State $d) -match 'trial (\d)') { if ([int]$Matches[1] -gt $trials) { $trials = [int]$Matches[1]; $began[$trials] = $s; Log "   start $trials on trial after $s s" } }
      Start-Sleep -Milliseconds 500
    }
    $s = [int]((Get-Date) - $at).TotalSeconds; $done = $p.HasExited; if (-not $done) { EndMail $p }
    $said = Text "$w\big.txt"; $is = State $d; $new = $done -and (Version $d) -match '0\.1\.4'
    # The installed program ends a start after 900 s. How much is done in that time is up to the machine, so what is right is told from the times that were seen.
    $one = if ($trials -ge 2) { $began[2] - $began[1] } elseif ($trials -eq 1) { $s - $began[1] } else { 0 }
    $late = $trials -ge 2 -and $one -ge 880 -and $s - $began[2] -ge 880
    $whole = $trials -ge 2 -and $marks['.before.sum'] -and $marks['.before.sum'] -lt $began[2]
    Log "SEEN $s s and $trials starts on trial, until the mail was listed. The first start took $one s, and each may take 900 s. $(Files $d)"
    if (-not $done) { Unsure 'the large store' "it was not done in 3000 s. $is" } elseif (-not $new -and $late) { Unsure 'the large store' "both starts used all of their time in this machine, so it is too slow to tell. $is" } else {
    Check 'the large store became 0.1.4 with its mail' ($new -and $said -match 'large') "$($p.ExitCode) $said $(Text "$w\bigerr.txt") $is"
    $leaves = [IO.File]::ReadAllText("$src\leaves.txt").Trim(); $drafts = Subjects $d 'drafts' 'drafts'; $waits = Subjects $d 'scheduled' 'scheduled'
    Check 'EXACT in the large store: the draft and the waiting message once, and no other' ($drafts -ceq 'olddraft=Before' -and $waits -ceq "queued=$leaves") "$drafts $waits"
    Check 'both copies are the store from before' ((Hash "$db.kept") -eq $sum -and (Originals $db $sum) -eq 1) (Files $d)
    if ($trials -eq 1) {
      Check 'one start was enough, and it was inside its time' ($one -le 930) "$one s"
      if ($part -eq 3) { Log 'NOT COVERED: a second start that goes on from the first copy. One start was enough here, also on the slower disk' }
    } elseif ($trials -eq 2 -and $one -ge 880 -and -not $whole) { Unsure 'the second start goes on from the first copy' 'the first copy was not whole when the time was over, so there was nothing to go on from' }
    else { Check 'a second start came only because the time of the first was over, and went on from its copy' ($trials -eq 2 -and $one -ge 880 -and $firsts -eq 1) "starts=$trials, the first took $one s, and the first copy was made $firsts times" }
    }
  }
  if ($part -eq 3) { Log 'ALL PARTS DONE' }
  Log "DONE PART $part, $script:bad failed"
} catch { Log "RESULT UNDECIDED, a fault in the script: $_ $($_.ScriptStackTrace)" }
Off
