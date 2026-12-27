# Runs ONLY inside the disposable VM (computer name DISPOSABLE), as the ordinary user, with invented mail and no network.
# The real old programs jump to the real 0.1.4. Windows is turned off between the parts, so every part is a cold start.
# LAUNCHER: decided by the program that was installed, at every start. UPDATE: decided by the version in use.
$ErrorActionPreference = 'Continue'
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { Write-Host 'Wrong machine, stopping.'; exit 1 }
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = "$env:USERPROFILE\bm5"
if (-not (Test-Path $w)) { New-Item -ItemType Directory $w | Out-Null }
$log = "$w\result-old.txt"
$utf = New-Object Text.UTF8Encoding $false
$script:bad = 0
function Log($t) { $l = "$(Get-Date -Format HH:mm:ss) $t"; Write-Host $l; [IO.File]::AppendAllText($log, "$l`r`n", $utf); Copy-Item $log "$src\result-old.txt" -Force -ErrorAction SilentlyContinue }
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

# The old programs need the runtime of Visual C++, which this Windows does not have. It is found by the path, so no folder of a program gets a file more.
$env:PATH = "$src\vc;$env:PATH"
$old = @(@{ v = 'v010'; n = '0\.1\.0'; f = 14 }, @{ v = 'v011'; n = '0\.1\.1'; f = 15 }, @{ v = 'v012'; n = '0\.1\.2'; f = 15 }, @{ v = 'v013'; n = '0\.1\.3'; f = 17 })
$part = 1; if (Test-Path "$w\part") { $part = [int][IO.File]::ReadAllText("$w\part") }
# The next start has the next part, however this one ends.
[IO.File]::WriteAllText("$w\part", "$($part + 1)")
$k = "$w\kept"
Watch (@(0, 20, 20, 20, 45, 25, 60)[$part])
try {
  $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
  Log "=== PART $part, Windows started $($boot.ToString('HH:mm:ss')), network adapters=$(@(Get-NetAdapter -ErrorAction SilentlyContinue).Count), processor=$env:PROCESSOR_ARCHITECTURE"
  if ($part -gt 1) { Check 'Windows has been off since the part before' ($boot.ToString('s') -ne [IO.File]::ReadAllText("$w\boot")) $boot }
  [IO.File]::WriteAllText("$w\boot", $boot.ToString('s'))

  if ($part -eq 1) {
    foreach ($o in $old) {
      Log "=== LAUNCHER $($o.v): straight to 0.1.4"
      $d = "$w\$($o.v)"; Install $d $o.v; $own = (Hash "$d\mail.exe")
      Check "$($o.v) runs" ((Version $d) -match $o.n)
      $r = Mail $d @('import', '--account', 'work', '--address', 'me@example.test', (Letter "mail$($o.v)")); Check 'mail is imported' ($r.code -eq 0) $r.said
      Versions $d
      # First without its signed text, then with one from somebody else, and last the real one.
      Put $d 'v014' '0.1.4'; Remove-Item "$d\versions\0.1.4\update.txt"; Choose $d '0.1.4' $o.f ''
      $r = Mail $d @('list'); $v = Version $d; Check 'LAUNCHER does not start 0.1.4 without a signature, and has its mail' ($v -match $o.n -and $r.said -match "mail$($o.v)") "$v $(State $d)"
      $t = [IO.File]::ReadAllText("$src\v014\update.txt"); $c = if ($t[0] -eq 'a') { 'b' } else { 'a' }
      [IO.File]::WriteAllText("$d\versions\0.1.4\update.txt", $c + $t.Substring(1), $utf); Choose $d '0.1.4' $o.f ''
      $r = Mail $d @('list'); $v = Version $d; Check 'LAUNCHER does not start 0.1.4 with a wrong signature, and has its mail' ($v -match $o.n -and $r.said -match "mail$($o.v)") "$v $(State $d)"
      Copy-Item "$src\v014\update.txt" "$d\versions\0.1.4\update.txt" -Force; Choose $d '0.1.4' $o.f ''
      $r = Mail $d @('list'); $v = Version $d; Check 'LAUNCHER starts 0.1.4 that is signed with the spare, and the mail is there' ($v -match '0\.1\.4' -and $r.said -match "mail$($o.v)" -and (State $d) -notmatch 'trial') "$v $(State $d)"
      Check 'the installed program is the same file as before' ((Hash "$d\mail.exe") -eq $own)
    }
    Log '=== An installed 0.1.2 that became 0.1.3 as an update, with the text that was published then'
    Install $k 'v012'; [void](Mail $k @('import', '--account', 'work', '--address', 'me@example.test', (Letter 'one')))
    Versions $k; Put $k 'v013' '0.1.3'; Copy-Item "$src\v013.update.txt" "$k\versions\0.1.3\update.txt"; Choose $k '0.1.3' 15 ''
    $r = Mail $k @('list'); $v = Version $k; Check 'LAUNCHER 0.1.2 starts the real 0.1.3' ($v -match '0\.1\.3' -and $r.said -match 'one' -and (State $k) -notmatch 'trial') "$v $(State $k)"
    [void](Mail $k @('import', '--account', 'work', (Letter 'two')))
  }
  if ($part -eq 2) {
    foreach ($o in $old) { $d = "$w\$($o.v)"; $r = Mail $d @('list'); $v = Version $d; Check "LAUNCHER $($o.v) starts 0.1.4 after a cold start, with the mail" ($v -match '0\.1\.4' -and $r.said -match "mail$($o.v)") "$v $(State $d)" }
    $r = Mail $k @('list'); $v = Version $k; Check 'LAUNCHER 0.1.2 starts 0.1.3 after a cold start' ($v -match '0\.1\.3' -and $r.said -match 'one' -and $r.said -match 'two') "$v $(State $k)"
    [IO.File]::WriteAllText("$w\sums", (Sums "$k\versions\0.1.3"))
    Put $k 'v014' '0.1.4'; Choose $k '0.1.4' 17 '0.1.3'
    $r = Mail $k @('list'); $v = Version $k; Check 'LAUNCHER 0.1.2 starts 0.1.4 after 0.1.3' ($v -match '0\.1\.4' -and $r.said -match 'two' -and (State $k) -notmatch 'trial') "$v $(State $k)"
    [void](Mail $k @('import', '--account', 'work', (Letter 'three')))
  }
  if ($part -eq 3) {
    $r = Mail $k @('list'); $v = Version $k; Check 'LAUNCHER 0.1.2 starts 0.1.4 after a cold start' ($v -match '0\.1\.4' -and $r.said -match 'three') "$v $(State $k)"
    $day = ((Mail $k @('--json', 'update', 'back', 'copy')).said | ConvertFrom-Json).copy
    $t = "$k\versions\0.1.3\update.txt"; $good = [IO.File]::ReadAllText($t)
    [IO.File]::WriteAllText($t, ($good -replace '"version"', '"version" '), $utf)
    $r = Mail $k @('update', 'back', 'copy', $day); $v = Version $k; $l = Mail $k @('list')
    Check 'UPDATE 0.1.4 refuses the kept 0.1.3 when its text is not the one that was published' ($r.code -ne 0 -and $r.said -match 'damaged' -and $v -match '0\.1\.4' -and $l.said -match 'three') "$($r.said) $v"
    [IO.File]::WriteAllText($t, $good, $utf)
    Check 'the kept 0.1.3 is as it was' ((Sums "$k\versions\0.1.3") -eq [IO.File]::ReadAllText("$w\sums"))
    $r = Mail $k @('update', 'back', 'copy', $day); $v = Version $k; $l = Mail $k @('list')
    Check 'UPDATE 0.1.4 goes back to the kept 0.1.3, with the mail from before' ($r.code -eq 0 -and $v -match '0\.1\.3' -and $l.said -match 'two' -and $l.said -notmatch 'three') "$($r.said) $v $(State $k)"
    [void](Mail $k @('import', '--account', 'work', (Letter 'four')))
    foreach ($o in $old) {
      $d = "$w\$($o.v)"; $j = (Mail $d @('--json', 'update', 'back', 'copy')).said; $day = try { ($j | ConvertFrom-Json).copy } catch { '' }
      $r = Mail $d @('update', 'back', 'copy', "$day"); $v = Version $d; $l = Mail $d @('list')
      Log "SEEN back from 0.1.4 to the installed $($o.v), which was skipped over: ended with $($r.code), now $v"
      # 0.1.4 cannot make a copy ready that has a format before 17, which is that of 0.1.3.
      if ($o.f -lt 17) { Check "UPDATE refuses to go back to the installed $($o.v) with a copy from before 0.1.3, and goes on with the mail" ($r.code -ne 0 -and $r.said -match 'before 0\.1\.3' -and $v -match '0\.1\.4' -and $l.said -match "mail$($o.v)") "$($r.said) $v $(State $d)" }
      else { Check "UPDATE goes back to the installed $($o.v) with the copy, and the mail is there" ($r.code -eq 0 -and $v -match $o.n -and $l.said -match "mail$($o.v)") "$($r.said) $v $(State $d)" }
    }
  }
  if ($part -eq 4) {
    $r = Mail $k @('list'); $v = Version $k; Check 'LAUNCHER 0.1.2 starts the kept 0.1.3 after a cold start' ($v -match '0\.1\.3' -and $r.said -match 'two' -and $r.said -match 'four') "$v $(State $k)"
    if (-not (Test-Path "$k\versions\0.1.4\mail.exe")) { Put $k 'v014' '0.1.4' }
    Choose $k '0.1.4' 17 '0.1.3'
    $r = Mail $k @('list'); $v = Version $k; Check 'and forward to 0.1.4 again' ($v -match '0\.1\.4' -and $r.said -match 'two' -and $r.said -match 'four' -and (State $k) -notmatch 'trial') "$v $(State $k)"
    # In each of these the copy cannot be made. Nothing may be changed in the store, and the version before has to go on.
    function Blocked($name, $what, $block, $free) {
      Log "=== The copy cannot be made: $what"
      $f = "$w\$name"; Install $f "v013"; [void](Mail $f @("import", "--account", "work", "--address", "me@example.test", (Letter $name))); [void](Mail $f @("list")); Versions $f; Put $f "v014" "0.1.4"
      $db = "$f\data\mail.db"; & $block $f; $sum = (Hash $db); Choose $f "0.1.4" 17 ""
      # This only tries the new version. A command that reads the mail also writes in the audit log of the store, so it comes after the sum.
      $r = Mail $f @("update", "try"); $v = Version $f; $after = (Hash $db); $log4 = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }
      $l = Mail $f @("list")
      Check "UPDATE changes nothing when $what" ($sum -eq $after -and $log4 -eq 0) ("log=$log4 " + (Get-ChildItem "$f\data" -Force | ForEach-Object { "$($_.Name)=$($_.Length)" }) -join " ")
      Check "0.1.3 is used when $what" ($v -match "0\.1\.3") "$v $($r.said) $(State $f)"
      Log "   its mail was there meanwhile: $($l.said -match $name). State: $(State $f)"
      & $free $f; $r = Mail $f @("list"); Check "the mail is there when it is over" ($r.said -match $name) "$($r.said) $(State $f)"
      Choose $f "0.1.4" 17 ""; $r = Mail $f @("list"); $v = Version $f; Check "and then it becomes 0.1.4" ($v -match "0\.1\.4" -and $r.said -match $name) "$v $($r.said) $(State $f)"
    }
    Blocked "way" "a folder has the name of the copy" { param($f) New-Item -ItemType Directory "$f\data\mail.db.before" | Out-Null; [IO.File]::WriteAllText("$f\data\mail.db.before\x", "x") } { param($f) Remove-Item "$f\data\mail.db.before" -Recurse }
    Blocked "held" "another program holds an older copy" { param($f) $script:hold = [IO.File]::Open("$f\data\mail.db.before", "Create", "ReadWrite", "None"); $script:hold.WriteByte(1); $script:hold.Flush() } { param($f) $script:hold.Close() }
    Blocked "heldnew" "another program holds the unfinished copy" { param($f) $script:hold = [IO.File]::Open("$f\data\mail.db.before.new", "Create", "ReadWrite", "None"); $script:hold.WriteByte(1); $script:hold.Flush() } { param($f) $script:hold.Close() }
    Blocked "readonly" "nobody may write over an older copy" { param($f) $o = "$f\data\mail.db.before"; [IO.File]::WriteAllText($o, "older"); [void](& icacls $o /inheritance:r /grant "test:(R)"); [void](& icacls "$f\data" /deny "test:(DC)") } { param($f) [void](& icacls "$f\data" /remove:d "test"); [void](& icacls "$f\data\mail.db.before" /grant "test:(F)") }

    Blocked "second" "a folder has the name of the unfinished second copy" { param($f) New-Item -ItemType Directory "$f\data\mail.db.original.new" | Out-Null; [IO.File]::WriteAllText("$f\data\mail.db.original.new\x", "x") } { param($f) Remove-Item "$f\data\mail.db.original.new" -Recurse }

    foreach ($o in @($old[3], $old[2])) {
    Log "=== The update from $($o.v) is killed at any moment"
    $rich = $o.f -eq 17; $odd = 0; $box = "work"
    $f = "$w\killed$($o.v)"; Install $f $o.v; if ($rich) { $box = "bulk"; Copy-Item "$src\queued.db" "$f\data\mail.db" }; $big = Letter "killed"; [IO.File]::AppendAllText($big, (("word" + "x" * 60 + "`r`n") * 200000), $utf)
    [void](Mail $f @("import", "--account", $box, "--address", "$box@example.test", $big))
    # More of the same, so that a copy takes long enough to be seen on its way.
    foreach ($m in 1..3) { $more = Letter "killed$m"; [IO.File]::AppendAllText($more, (("word" + "x" * 60 + "`r`n") * 200000), $utf); [void](Mail $f @("import", "--account", $box, $more)) }
    [void](Mail $f @("list")); Versions $f; Put $f "v014" "0.1.4"
    $db = "$f\data\mail.db"; Copy-Item "$f\data" "$f\first" -Recurse; $sum = (Hash $db); $lost = 0; $changed = 0; $other = 0; $inCopy = 0; $inChange = 0; $seen = @{}
    # At least 24 times, and then until it was hit in both of the places that matter.
    $stop = (Get-Date).AddMinutes(12)
    for ($n = 0; $n -lt 60 -and (Get-Date) -lt $stop -and ($n -lt 24 -or $inCopy -eq 0 -or $inChange -eq 0); $n++) {
      Again "$f\first" "$f\data"; Choose $f "0.1.4" $o.f ""
      $x = Start-Process "$f\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\killed.txt"
      # Every second one is killed after a time that grows. The others wait until it copies, or until it has noted the copy and changes the store.
      $aim = @('time', 'copy', 'time', 'change')[$n % 4]
      if ($aim -eq 'time') { Start-Sleep -Milliseconds (20 + 45 * $n); Strike $x (Inner $x) }
      if ($aim -eq 'copy') { [void](KillAt $x { (Test-Path "$db.before.new") -or (Test-Path "$db.original.new") } 30) }
      if ($aim -eq 'change') { [void](KillAt $x { (Peek "$f\versions\state") -match "(?m)^copy " } 30 (($n - 3) % 32)) }
      $copying = (Test-Path "$db.before.new") -or (Test-Path "$db.original.new"); $copy = Test-Path "$db.before"; $kept = Test-Path "$db.kept"; $noted = (State $f) -match "/ copy "; $same = $sum -eq (Hash $db) -and -not ((Test-Path "$db-wal") -and (Get-Item "$db-wal").Length -gt 0)
      $whole = (Hash "$db.before") -eq $sum -or (Hash "$db.kept") -eq $sum
      if (($copying -or $copy) -and -not $noted -and -not $kept) { $inCopy++ }; if ($noted -and -not $same) { $inChange++ }
      $seen["copying=$copying copy=$copy kept=$kept noted=$noted same=$same"]++
      if (-not $same -and -not $whole) { $changed++; Log "   $n`: the store was changed without a whole copy: $(State $f)" }
      $r = Run "$f\mail.exe" @("--store", $db, "list"); if ($r.said -notmatch "killed") { $lost++; Log "   $n`: the mail is not there: $($r.said) $(State $f)" }
      if ($rich) { $is = "$(Subjects $f 'list' 'threads')|$(Subjects $f 'drafts' 'drafts')|$(Subjects $f 'scheduled' 'scheduled')"; if ($is -cne "first,killed,killed1,killed2,killed3,second|olddraft=Before|queued=$([IO.File]::ReadAllText("$src\leaves.txt").Trim())") { $odd++; Log "   $n`: something is missing or there twice: $is" } }
      if ((State $f) -match "now 0\.1\.4" -and (Hash "$db.kept") -ne $sum) { $other++; Log "   $n`: the copy that is kept is not the store from before: $(State $f)" }
    }
    foreach ($kind in $seen.Keys) { Log "   $($seen[$kind]) times $kind" }
    $what = "UPDATE from $($o.v) never changes the store before there is a whole copy, killed $n times, $inCopy of them while it copied and $inChange while it changed the store"
    if ($changed -eq 0 -and ($inCopy -eq 0 -or $inChange -eq 0)) { Unsure $what 'it has to be killed at least once in each of the two' } else { Check $what ($changed -eq 0) }
    Check "the mail is there after each of them" ($lost -eq 0)
    if ($rich) { Check "EXACT after each of $n kills: each message, draft and waiting message once, and no other" ($odd -eq 0 -and $n -gt 0) "$odd times" }
    Check "the copy that is kept is always the store from before the first try" ($other -eq 0)
    }
  }
  if ($part -eq 5) {
    $leaves = [IO.File]::ReadAllText("$src\leaves.txt").Trim(); $sum = (Hash "$src\queued.db")
    # The first store, on trial with 0.1.4, which was killed for the first time while it changed the store. It has made its copies itself.
    function Cut($f, $before) {
      $db = "$f\data\mail.db"; $stop = (Get-Date).AddMinutes(3)
      # Nothing can be written with this name, so 0.1.4 cannot end its trial after it has changed the store.
      New-Item -ItemType Directory "$db.kept.from" | Out-Null; [IO.File]::WriteAllText("$db.kept.from\x", "x")
      for ($n = 0; $n -lt 60 -and (Get-Date) -lt $stop; $n++) {
        Get-ChildItem "$f\data" -Filter "mail.db*" -File | Remove-Item -Force; Copy-Item "$src\queued.db" $db; Choose $f "0.1.4" 17 $before
        $x = Start-Process "$f\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\cut.txt"
        [void](KillAt $x { (Peek "$f\versions\state") -match "(?m)^copy " } 30 ($n % 40))
        $s = State $f; $long = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }
        if ($s -match "trial 1" -and $s -match "/ copy " -and ($long -gt 0 -or (Hash $db) -ne $sum)) { Log "   killed $($n + 1) times until it was changing the store: $s"; return $true }
      }
      return $false
    }
    foreach ($who in "0.1.3 installed", "0.1.3 after an installed 0.1.2") { foreach ($how in "killed twice", "newer and whole", "newer and unreadable") {
      $what = "$who, $how"; Log "=== The trial of 0.1.4 fails: $what"
      $f = "$w\own" + ($what -replace '[^a-z0-9]', ''); $db = "$f\data\mail.db"; $before = ""
      if ($who -eq "0.1.3 installed") { Install $f "v013"; Versions $f } else { Install $f "v012"; Versions $f; Put $f "v013" "0.1.3"; Copy-Item "$src\v013.update.txt" "$f\versions\0.1.3\update.txt"; $before = "0.1.3" }
      Put $f "v014" "0.1.4"
      if (-not (Cut $f $before)) { Unsure $what "it was never killed while it changed the store. $(State $f)"; continue }
      $new = $null
      if ($how -eq "killed twice") {
        $x = Start-Process "$f\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\cut.txt"
        # Until the program on trial is there for the second time, or for two seconds after that was noted.
        $script:noted = $null; $script:ran = $false
        [void](KillAt $x { if (-not $script:noted -and (Peek "$f\versions\state") -match "(?m)^trial 2 ") { $script:noted = Get-Date }; if ($script:noted) { $script:ran = [bool](Inner $x); $script:ran -or ((Get-Date) - $script:noted).TotalSeconds -gt 2 } } 30)
        if (-not $script:ran) { Unsure "the second kill, $what" "0.1.4 was not seen running then" }
        if ((State $f) -notmatch "trial 2") { Unsure $what "it was not killed during its second start. $(State $f)"; continue }
      } else {
        # What 0.1.4 can have done before its last start failed: a new message and a new draft, and the message that waited was sent.
        Get-ChildItem "$f\data" -Filter "mail.db-*" -File | Where-Object { $_.Name -match '-(wal|shm)$' } | Remove-Item -Force; Copy-Item "$src\after.db" $db -Force
        if ($how -eq "newer and unreadable") { $junk = New-Object byte[] 16384; for ($i = 0; $i -lt $junk.Length; $i++) { $junk[$i] = 90 }; $s = [IO.File]::Open($db, "Open", "Write", "None"); $s.Write($junk, 0, $junk.Length); $s.Close() }
        $t = [IO.File]::ReadAllText("$f\versions\state"); [IO.File]::WriteAllText("$f\versions\state", $t.Replace("trial 1 ", "trial 2 "), $utf); $new = (Hash $db)
      }
      Remove-Item "$db.kept.from" -Recurse -Force; Log "   before: $(State $f) $(Files $f)"
      $told = ""; for ($n = 0; $n -lt 3; $n++) { $told += (Mail $f @("list")).said + " / " }
      $v = Version $f; Log "   after: $(State $f) $(Files $f)"
      Check "0.1.3 goes on by itself: $what" ($v -match "0\.1\.3" -and (State $f) -match "bad 0\.1\.4") "$v $(State $f)"
      Exact "in the copy that was put back by itself: $what" $f "first,second" "olddraft=Before" "queued=$leaves"
      if ($new) {
        $at = @(Get-ChildItem "$f\data" -File | Where-Object { (Hash $_.FullName) -eq $new } | ForEach-Object { $_.Name })
        Log "RISK SEEN ${what}: the later message and the later draft are not shown, and the message that had been sent waits to be sent again. The later store is $(if ($at) { "kept as $($at -join ',')" } else { 'not kept anywhere' }). The owner was told: $($told -replace '\s+', ' ')"
        if ($how -eq "newer and unreadable") { Check "the store that nothing can read is whole beside it: $what" ($at -contains "mail.db.damaged") (Files $f) }
      }
      $copy = @(Get-ChildItem "$f\data" -Filter "mail.db.original-*" -File | Where-Object { (Hash $_.FullName) -eq $sum })
      Check "the extra copy is the store from before, byte for byte: $what" ($copy.Count -eq 1) (Files $f)
      if ($copy.Count -eq 1) { foreach ($p in "v013", "v014") {
        $g = "$f\look$p"; Install $g $p; Copy-Item $copy[0].FullName "$g\data\mail.db"
        Exact "in the extra copy, opened with ${p}: $what" $g "first,second" "olddraft=Before" "queued=$leaves"
      } }
    } }
  }
  if ($part -eq 6) {
    foreach ($o in $old) { foreach ($how in 'log', 'unreadable', 'late') {
      Log "=== LAUNCHER $($o.v): the trial of 0.1.4 fails after it changed the store, and $(switch ($how) { 'log' { 'another program has the log' } 'unreadable' { 'nothing can read the store when 0.1.4 begins once more' } 'late' { 'nothing can read the store after its last start' } })"
      $f = "$w\lost$($o.v)$how"; $name = "only$($o.v)$how"; $db = "$f\data\mail.db"
      Install $f $o.v; [void](Mail $f @("import", "--account", "work", "--address", "me@example.test", (Letter $name))); [void](Mail $f @("list")); Versions $f; Put $f "v014" "0.1.4"
      if (Test-Path "$db-wal") { $l = (Get-Item "$db-wal").Length; Check "nothing is in the log before the update from $($o.v)" ($l -eq 0) "$l" }
      $sum = (Hash $db)
      # Nothing can be written with this name, so 0.1.4 cannot end its trial after it has changed the store.
      New-Item -ItemType Directory "$db.kept.from" | Out-Null; [IO.File]::WriteAllText("$db.kept.from\x", "x")
      $hold = $null; $met = $false; $stop = (Get-Date).AddMinutes(3)
      [IO.File]::WriteAllBytes("$w\first.db", [IO.File]::ReadAllBytes($db))
      for ($n = 0; $n -lt 60 -and -not $met -and (Get-Date) -lt $stop; $n++) {
        Get-ChildItem "$f\data" -Filter "mail.db*" -File | Remove-Item -Force; Copy-Item "$w\first.db" $db; Choose $f "0.1.4" $o.f ""
        $x = Start-Process "$f\mail.exe" -ArgumentList "--store `"$db`" list" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$w\lost.txt"
        # It is killed a moment after it has noted that there is a copy, so while it changes the store.
        [void](KillAt $x { (Peek "$f\versions\state") -match "(?m)^copy " } 30 ($n % 40))
        $s = State $f; $long = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }; $other = (Hash $db) -ne $sum
        $met = $s -match "trial 1" -and $s -match "/ copy " -and ($long -gt 0 -or ($how -ne 'log' -and $other))
      }
      # That is about the time of the kill, and says nothing about the program.
      if (-not $met) { Unsure "a trial that fails, with $($o.v), $how" "it was killed $n times, and never while it changed the store with something in the log. $(State $f)"; continue }
      Log "   killed $n times until it was on trial with a store that is being changed, with $long bytes in the log: $(State $f)"
      if ($how -eq 'log') {
        # As after a second start that was killed too. The installed program puts the copy back now, and another program looks at the log: others can read and write it, but not remove it.
        $t = [IO.File]::ReadAllText("$f\versions\state"); [IO.File]::WriteAllText("$f\versions\state", $t.Replace("trial 1 ", "trial 2 "), $utf)
        $hold = [IO.File]::Open("$db-wal", "Open", "ReadWrite", "ReadWrite")
      } else {
        $junk = New-Object byte[] 16384; for ($i = 0; $i -lt $junk.Length; $i++) { $junk[$i] = 90 }
        $s = [IO.File]::Open($db, "Open", "Write", "None"); $s.Write($junk, 0, $junk.Length); $s.Close(); Remove-Item "$db-wal" -Force -ErrorAction SilentlyContinue
        $spoiled = (Hash $db); $first = Files $f
        if ($how -eq 'late') { $t = [IO.File]::ReadAllText("$f\versions\state"); [IO.File]::WriteAllText("$f\versions\state", $t.Replace("trial 1 ", "trial 2 "), $utf) }
      }
      $all = $true; $told = ''
      for ($n = 1; $n -le 5; $n++) {
        $r = Mail $f @("list"); $told += $r.said; $got = @(Get-ChildItem "$f\data" -Filter "mail.db.original-*" -File | Where-Object { (Hash $_.FullName) -eq $sum }).Count
        Log "   start $n`: whole second copies=$got, log=$(if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 'none' }), mail=$($r.said -match $name), $(State $f)"
        if ($got -lt 1) { $all = $false }
      }
      Check "a whole copy of the first store is there after each of five starts of $($o.v), $how" $all (Files $f)
      if ($how -eq 'unreadable') {
        Check "0.1.4 says that it cannot read the mail and has put nothing in its place, under $($o.v)" ($told -match 'cannot read your mail, and has put nothing in its place') $told
        Check "0.1.4 leaves a store that cannot be read and its copy alone, and $($o.v) puts nothing over it" ((Hash $db) -eq $spoiled -and (Test-Path "$db.before") -and (Hash "$db.before") -eq $sum -and -not (Test-Path "$db.damaged")) "$first then $(Files $f) $(State $f)"
      }
      if ($how -eq 'late') {
        # The installed program is older than this rule. Nothing may be gone after it.
        Check "$($o.v) puts the copy in its place by itself then, and the store that cannot be read is whole beside it" ($r.said -match $name -and (Test-Path "$db.damaged") -and (Hash "$db.damaged") -eq $spoiled) "$first then $(Files $f) $(State $f)"
      }
      Check "0.1.4 did fail with $($o.v), $how" ((State $f) -match 'bad 0\.1\.4') (State $f)
      if ($hold) { $hold.Close() }
      # By hand, as the notes say it.
      EndMail $null
      New-Item -ItemType Directory "$f\away" | Out-Null
      foreach ($e in '', '-wal') { if (Test-Path "$db$e") { Move-Item "$db$e" "$f\away" } }
      Copy-Item (Get-ChildItem "$f\data" -Filter "mail.db.original-*" -File | Where-Object { (Hash $_.FullName) -eq $sum } | Select-Object -First 1).FullName $db
      $r = Mail $f @("list"); $v = Version $f; Check "the second copy is put back by hand, and $($o.v) has the mail" ($v -match $o.n -and $r.said -match $name) "$v $($r.said) $(State $f)"
    } }
    Log 'ALL PARTS DONE'
  }
  Log "DONE PART $part, $script:bad failed"
} catch { Log "RESULT UNDECIDED, a fault in the script: $_ $($_.ScriptStackTrace)" }
Off
