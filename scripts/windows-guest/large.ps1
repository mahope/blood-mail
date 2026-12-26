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
# Reads a file that a program can replace at the same time, and is not in its way.
function Peek($f) { try { $s = [IO.File]::Open($f, 'Open', 'Read', 'ReadWrite, Delete'); try { (New-Object IO.StreamReader $s).ReadToEnd() } finally { $s.Close() } } catch { '' } }
function State($dir) { if (Test-Path "$dir\versions\state") { ((Peek "$dir\versions\state") -replace "`n", ' / ') } else { 'no state' } }
# What the version in use writes itself when it has fetched and approved another. There is no network here, so this script does it.
function Choose($dir, $now, $format, $before) { [IO.File]::WriteAllText("$dir\versions\state", "mail versions 1`nnow $now`nbefore $format $before`ntrial 0 mail`nend`n", $utf) }
function Install($dir, $v) { New-Item -ItemType Directory $dir, "$dir\data" | Out-Null; Copy-Item "$src\$v\*" $dir -Recurse }
function Versions($dir) { [void](Mail $dir @('update', '--check')); if (-not (Test-Path "$dir\versions")) { New-Item -ItemType Directory "$dir\versions" | Out-Null; Log '   the folder for versions was made by this script' } }
function Files($dir) { (Get-ChildItem "$dir\data" -Force | Sort-Object Name | ForEach-Object { "$($_.Name)=$($_.Length)" }) -join ' ' }
function Put($dir, $from, $version) { Copy-Item "$src\$from" "$dir\versions\$version" -Recurse }
function Version($dir) { (Mail $dir @('version')).said }
# The files of a version by their sums, to see that nothing was changed.
function Sums($dir) { (Get-ChildItem $dir -Recurse -File | Sort-Object FullName | ForEach-Object { (Get-FileHash $_.FullName).Hash }) -join '' }


$env:PATH = "$src\vc;$env:PATH"
$part = 1; if (Test-Path "$w\part") { $part = [int][IO.File]::ReadAllText("$w\part") }
function Size($p) { if (Test-Path $p) { (Get-Item $p).Length } else { 0 } }
function Originals($db, $sum) { @(Get-ChildItem (Split-Path $db) -Filter "mail.db.original-*" -File | Where-Object { $_.Name -notmatch 'seen$' -and (Get-FileHash $_.FullName).Hash -eq $sum }).Count }
try {
  $slow = "$((Get-Volume -FileSystemLabel SLOW).DriveLetter):"; $big = "$((Get-Volume -FileSystemLabel BIG).DriveLetter):"
  Log "=== PART $part, the slow disk is $slow with $((Get-PSDrive $slow[0]).Free) bytes free"
  # The program is on the disk of Windows, because everybody can write on the slow one, and then it would not be used. The mail is there.
  function Fresh { if (Test-Path "$d\data") { [IO.Directory]::Delete("$d\data") }; foreach ($x in $d, "$slow\data") { if (Test-Path $x) { Remove-Item $x -Recurse -Force } }; Install $d 'v013'; Remove-Item "$d\data"; New-Item -ItemType Directory "$slow\data" | Out-Null; New-Item -ItemType Junction -Path "$d\data" -Target "$slow\data" | Out-Null }
  $d = "$w\p"; $db = "$d\data\mail.db"; $bad0 = $script:bad
  if ($part -eq 1) {
    Fresh; Copy-Item "$big\mid.db" $db
    [void](Mail $d @('list')); Versions $d; Put $d 'v014' '0.1.4'; Copy-Item $db "$w\mid.db"; $sum = (Get-FileHash $db).Hash
    Log "=== 0.1.4 is killed by a program from outside at three places, with a store of $(Size $db) bytes"
    foreach ($where in 'first', 'named', 'second', 'change') {
      Get-ChildItem "$d\data" -File | Remove-Item -Force; Copy-Item "$w\mid.db" $db; Choose $d '0.1.4' 17 ''
      $x = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt"
      $end = (Get-Date).AddSeconds(300); $hit = $false
      while ((Get-Date) -lt $end -and -not $hit -and -not $x.HasExited) {
        $hit = switch ($where) { 'first' { (Size "$db.before.new") -gt 50MB } 'named' { Test-Path "$db.before" } 'second' { (Size "$db.original.new") -gt 50MB } 'change' { (Peek "$d\versions\state") -match 'copy ' } }
      }
      Get-Process mail -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Milliseconds 300
      Log "   killed at '$where', hit=${hit}: $(Files $d) $(State $d)"
      Check "the kill came at the right place: $where" $hit
      $wal = Size "$db-wal"; $same = (Get-FileHash $db).Hash -eq $sum
      if ($where -eq 'change') { $o = Originals $db $sum; Check 'killed around the change: the store is as it was, or both copies are' (($same -and $wal -eq 0) -or ($o -eq 1 -and (Get-FileHash "$db.before").Hash -eq $sum)) "same=$same log=$wal second copies=$o" }
      else { Check "killed in the $where copy: the store is byte for byte the same" ($same -and $wal -eq 0) "same=$same log=$wal"; Check "killed in the $where copy: what is half done does not count" ((State $d) -notmatch 'copy ' -and (Originals $db $sum) -eq 0) (State $d) }
      if ($where -eq 'first') { Check 'the half first copy does not have the name of a copy' (-not (Test-Path "$db.before")) }
      if ($where -eq 'second') { Check 'the first copy was read again before the second one was begun' (Test-Path "$db.before.sum") (Files $d) }
      if ($where -eq 'named' -or $where -eq 'second') {
        # The version before is used in between, and has new mail. The copy from the first start is whole then, but old.
        Remove-Item "$d\versions\state"; $r = Mail $d @('import', '--account', 'work', '--address', 'me@example.test', (Letter "since$where"))
        $v = Version $d; Check "0.1.3 has new mail between the two starts after '$where'" ($r.code -eq 0 -and $v -match '0\.1\.3' -and (Size "$db-wal") -eq 0) "$v $($r.said) $(Files $d)"
        $was = $sum; $sum = (Get-FileHash $db).Hash; Choose $d '0.1.4' 17 ''
        Check "the old copy is there and is not the store any more after '$where'" ((Test-Path "$db.before") -and (Get-FileHash "$db.before").Hash -eq $was -and $sum -ne $was) (Files $d)
      }
      # A start that fails is followed by another by itself, so they are counted.
      $begun = if ((State $d) -match 'trial (\d)') { [int]$Matches[1] } else { 0 }; $most = $begun
      $again = $false; $p = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt" -RedirectStandardError "$w\kerr.txt"; $h = $p.Handle
      $end = (Get-Date).AddSeconds(600)
      while (-not $p.HasExited -and (Get-Date) -lt $end) { if (Test-Path "$db.before.new") { $again = $true }; if ((State $d) -match 'trial (\d)' -and [int]$Matches[1] -gt $most) { $most = [int]$Matches[1] } }
      if (-not $p.HasExited) { Get-Process mail -ErrorAction SilentlyContinue | Stop-Process -Force }
      $r = @{ code = $p.ExitCode; said = [IO.File]::ReadAllText("$w\k.txt") }; $e = [IO.File]::ReadAllText("$w\kerr.txt"); $v = Version $d
      Check "one start was enough after '$where'" ($r.code -eq 0 -and $most -eq $begun + 1 -and $e.Trim() -eq '') "code=$($r.code) starts=$begun to $most $e"
      if ($where -eq 'named' -or $where -eq 'second') { Check "the old copy was made again after '$where', and the new mail is there" ($again -and $r.said -match "since$where") "again=$again $($r.said)" }
      Check "the next start after '$where' becomes 0.1.4 with the mail" ($v -match '0\.1\.4' -and $r.said -match 'large') "$v $($r.code) $($r.said) $(State $d)"
      Check "nothing half is left after '$where'" (-not (Test-Path "$db.before") -and -not (Test-Path "$db.before.new") -and -not (Test-Path "$db.original.new") -and -not (Test-Path "$db.before.sum")) (Files $d)
      Check "both copies are the store from before after '$where'" ((Get-FileHash "$db.kept").Hash -eq $sum -and (Originals $db $sum) -eq 1) (Files $d)
      $sum = (Get-FileHash "$w\mid.db").Hash
    }
    Log '=== 0.1.4 is installed by hand over the mail of 0.1.3, and is ended while it copies'
    Get-ChildItem "$d\data" -File | Remove-Item -Force; Copy-Item "$w\mid.db" $db; Remove-Item "$d\versions\state"
    $n = "$w\byhand"; Copy-Item "$src\v014" $n -Recurse
    $x = Start-Process "$n\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\k.txt"
    $end = (Get-Date).AddSeconds(300); $hit = $false
    while ((Get-Date) -lt $end -and -not $hit -and -not $x.HasExited) { $hit = (Size "$db.original.new") -gt 50MB }
    Get-Process mail -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Milliseconds 300
    Check 'by hand: the kill came while it copied' $hit (Files $d)
    Check 'by hand: the store is byte for byte the same' ((Get-FileHash $db).Hash -eq $sum -and (Size "$db-wal") -eq 0) (Files $d)
    Check 'by hand: the half copy does not have the name of a copy' ((Test-Path "$db.original.new") -and (Originals $db $sum) -eq 0) (Files $d)
    $r = Run "$n\mail.exe" @('--store', $db, 'list') 600
    Check 'by hand: the next start makes one whole copy, and then the store is changed' ($r.code -eq 0 -and $r.said -match 'large' -and (Originals $db $sum) -eq 1 -and -not (Test-Path "$db.original.new") -and (Get-FileHash $db).Hash -ne $sum) "$($r.code) $($r.said) $(Files $d)"
    $r = Mail $d @('list'); Check 'by hand: 0.1.3 says that the store is too new for it' ($r.code -ne 0 -and $r.said -match 'newer version') $r.said
    # Back to 0.1.3, as the notes say it.
    Get-Process mail -ErrorAction SilentlyContinue | Stop-Process -Force; New-Item -ItemType Directory "$d\away" | Out-Null
    foreach ($e in '', '-wal') { if (Test-Path "$db$e") { Move-Item "$db$e" "$d\away" } }
    $o = @(Get-ChildItem "$d\data" -Filter 'mail.db.original-*' -File | Where-Object { $_.Name -match '^mail\.db\.original-[0-9a-f]{16}$' } | Sort-Object LastWriteTime -Descending)[0].FullName; Copy-Item $o $db
    $r = Mail $d @('list'); $v = Version $d; Check 'by hand: 0.1.3 has the mail again with the copy' ($r.code -eq 0 -and $r.said -match 'large' -and $v -match '0\.1\.3' -and (Get-FileHash $o).Hash -eq $sum) "$v $($r.said) $(Files $d)"
    $r = Run "$n\mail.exe" @('--store', $db, 'list') 600; Check 'by hand: and 0.1.4 can use it once more' ($r.code -eq 0 -and $r.said -match 'large') "$($r.code) $($r.said)"
  }
  if ($part -eq 2 -or $part -eq 3) {
    Fresh; Copy-Item "$big\big.db" $db; [void](Run "$d\mail.exe" @('--store', $db, 'list') 600); Versions $d; Put $d 'v014' '0.1.4'
    $sum = (Get-FileHash $db).Hash; Choose $d '0.1.4' 17 ''
    Log "=== A store of $(Size $db) bytes"
    $at = Get-Date; $p = Start-Process "$d\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\big.txt" -RedirectStandardError "$w\bigerr.txt"; $h = $p.Handle
    $marks = @{}; $trials = 0; $firsts = 0; $on = $false
    while (-not $p.HasExited -and ((Get-Date) - $at).TotalSeconds -lt 3000) {
      $s = [int]((Get-Date) - $at).TotalSeconds
      foreach ($e in '.before.new', '.before', '.before.sum', '.original.new', '.kept') { if (-not $marks[$e] -and (Test-Path "$db$e")) { $marks[$e] = $s; Log "   $e is there after $s s" } }
      $is = Test-Path "$db.before.new"; if ($is -and -not $on) { $firsts++ }; $on = $is
      if ((State $d) -match 'trial (\d)') { if ([int]$Matches[1] -gt $trials) { $trials = [int]$Matches[1]; Log "   start $trials on trial after $s s" } }
      Start-Sleep -Milliseconds 500
    }
    $s = [int]((Get-Date) - $at).TotalSeconds; $said = [IO.File]::ReadAllText("$w\big.txt")
    Log "SEEN $s s and $trials starts on trial, until the mail was listed. Each start may take 900 s. $(Files $d)"
    Check 'the large store became 0.1.4 with its mail' ((Version $d) -match '0\.1\.4' -and $said -match 'large') "$($p.ExitCode) $said $([IO.File]::ReadAllText("$w\bigerr.txt")) $(State $d)"
    Check 'both copies are the store from before' ((Get-FileHash "$db.kept").Hash -eq $sum -and (Originals $db $sum) -eq 1) (Files $d)
    if ($part -eq 2) { Check 'one start is enough on this disk' ($trials -eq 1 -and $s -lt 900) } else { Check 'on the slower disk a second start was needed, and went on from the first' ($trials -eq 2 -and $firsts -eq 1) "starts=$trials, the first copy was made $firsts times" }
  }
  if ($part -eq 3) { Log 'ALL PARTS DONE' }
  [IO.File]::WriteAllText("$w\part", "$($part + 1)")
  Log "DONE PART $part, $script:bad failed"
} catch { Log "RESULT UNDECIDED, a fault in the script: $_ $($_.ScriptStackTrace)" }
Get-Process mail, mail-app -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
Stop-Computer -Force
