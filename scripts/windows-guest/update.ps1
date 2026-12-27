# Runs ONLY inside the disposable VM (computer name DISPOSABLE), as the ordinary user and not as administrator, with invented mail and no network.
# The real 0.1.3 becomes the real 0.1.4, is used, goes back with the copy, and forward again. What a test could not decide says UNDECIDED.
# NOT TRIED is only said about the window, when no version can open one in this machine, and about the runtime, when Windows has it itself. NOT COVERED is what these programs cannot show.
$ErrorActionPreference = 'Continue'
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { Write-Host 'Wrong machine, stopping.'; exit 1 }
$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = "$env:USERPROFILE\bm4"
$again = Test-Path $w
if (-not $again) { New-Item -ItemType Directory $w | Out-Null }
$log = "$w\result-update.txt"
$utf = New-Object Text.UTF8Encoding $false
$script:bad = 0
function Log($t) { $l = "$(Get-Date -Format HH:mm:ss) $t"; Write-Host $l; [IO.File]::AppendAllText($log, "$l`r`n", $utf); Copy-Item $log "$src\result-update.txt" -Force -ErrorAction SilentlyContinue }
function Check($what, $ok, $more = '') { if ($ok) { Log "RESULT PASSED $what" } else { $script:bad++; Log "RESULT FAILED $what"; Log "   $more" } }
. "$src\common.ps1"
if ($again) { Unsure 'the update' 'this script has run here already'; Off }
Watch 30
# Starts a program and waits at most so many seconds. Gives what it ended with and what it said.
function Run($exe, $list, $seconds = 90) {
  $i = New-Object Diagnostics.ProcessStartInfo $exe
  $i.Arguments = ($list | ForEach-Object { '"' + $_ + '"' }) -join ' '
  $i.UseShellExecute = $false; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true; $i.CreateNoWindow = $true
  $i.StandardOutputEncoding = $utf; $i.StandardErrorEncoding = $utf
  $x = [Diagnostics.Process]::Start($i); $o = $x.StandardOutput.ReadToEndAsync(); $e = $x.StandardError.ReadToEndAsync()
  if (-not $x.WaitForExit($seconds * 1000)) { $x.Kill(); return @{ code = 'TIMEOUT'; said = '' } }
  $all = ($o.Result + $e.Result).Trim()
  return @{ code = $x.ExitCode; said = $all }
}
function Mail($dir, $list) { $r = Run "$dir\mail.exe" (@('--store', "$dir\data\mail.db") + $list); Log "   mail $($list -join ' ') -> $($r.code): $(($r.said -replace '\s+', ' ').Substring(0, [Math]::Min(300, ($r.said -replace '\s+', ' ').Length)))"; return $r }
function Letter($name) {
  $f = "$w\$name.eml"
  [IO.File]::WriteAllText($f, "From: Bo <bo@example.test>`r`nTo: me@example.test`r`nSubject: $name`r`nDate: Tue, 1 Dec 2026 10:00:00 +0100`r`nMessage-ID: <$name@example.test>`r`n`r`nHello from $name.`r`n", $utf)
  return $f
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
function Files($dir) { (Get-ChildItem "$dir\data" -Force | Sort-Object Name | ForEach-Object { "$($_.Name)=$($_.Length)" }) -join ' ' }
# What the program writes itself when it has fetched a version and chosen it, for the one that was installed.
function Choose($dir, $lead) { [IO.File]::WriteAllText("$dir\versions\state", "mail versions 1`nnow 0.1.4`nbefore 17 `ntrial 0 $lead`nend`n", $utf) }
function Install($dir) {
  New-Item -ItemType Directory $dir, "$dir\data" | Out-Null
  Copy-Item "$src\v013\*" $dir -Recurse; Copy-Item "$src\vc\vcruntime140.dll" $dir
}
function Fetch($dir) { if (-not (Test-Path "$dir\versions")) { New-Item -ItemType Directory "$dir\versions" | Out-Null; Shut "$dir\versions"; Log '   the folder for versions was made by this script' }; Copy-Item "$src\v014" "$dir\versions\0.1.4" -Recurse; Shut "$dir\versions\0.1.4" }

try {
  $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')
  $net = @(Get-NetAdapter -ErrorAction SilentlyContinue).Count
  $vc = @('System32', 'SysWOW64') | Where-Object { Test-Path "$env:windir\$_\vcruntime140.dll" }
  Log "=== Conditions: user=$env:USERNAME administrator=$admin network adapters=$net processor=$env:PROCESSOR_ARCHITECTURE runtime in Windows=$($vc -join ',') $((Get-CimInstance Win32_OperatingSystem).Caption)"
  if ($net -ne 0) { Unsure 'the update' 'there is a network, and there may not be one'; Off }
  $small = Drive 'SMALL'

  Log '=== 1. 0.1.4 without the Visual C++ runtime'
  if ($vc) { Log 'RESULT NOT TRIED without the runtime: this Windows has it itself' } else {
    # Without this, Windows shows a box about a file that is missing, and the program does not end before somebody answers.
    Add-Type -Namespace Own -Name Errors -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetErrorMode(uint mode);'
    [void][Own.Errors]::SetErrorMode(0x8003)
    New-Item -ItemType Directory "$w\ren" | Out-Null; Copy-Item "$src\v014\*" "$w\ren" -Recurse
    $r = Run "$w\ren\mail.exe" @('version')
    if ($r.code -eq 'TIMEOUT') { Unsure 'mail.exe of 0.1.4 without the runtime' 'it did not end, as when Windows shows a box' } else { Check 'mail.exe of 0.1.4 starts without it' ($r.code -eq 0 -and $r.said -match '0\.1\.4') "$($r.code) $($r.said)" }
    $o = Run "$src\v013\mail.exe" @('version')
    if ($o.code -eq 'TIMEOUT') { Unsure '0.1.3 without the runtime' 'it did not end, as when Windows shows a box' } else { Check 'and 0.1.3 does not, so the test can see it' ($o.code -eq -1073741515) "$($o.code) $($o.said)" }
    $env:LOCALAPPDATA = "$w\ren\local"; New-Item -ItemType Directory $env:LOCALAPPDATA | Out-Null
    # With an output that goes to a file it is started without the shell, and then it has the error mode of this script.
    $x = Start-Process "$w\ren\mail-app.exe" -PassThru -RedirectStandardError "$w\ren\said.txt"; $h = $x.Handle; $has = $false
    for ($n = 0; $n -lt 60 -and -not $has -and -not $x.HasExited; $n++) { Start-Sleep 1; try { $x.Refresh(); $has = $x.MainWindowHandle -ne [IntPtr]::Zero } catch { } }
    # A window needs more than the runtime, and section 6 is about that. Here only a missing file is a failure, or a fault of the system.
    if (-not $x.HasExited) {
      Check 'mail-app.exe of 0.1.4 starts without it' $true; Log "   it runs, $(if ($has) { "with the window '$($x.MainWindowTitle)'" } else { "and has no window after $n s" })"
      if ($has) { [void]$x.CloseMainWindow(); Start-Sleep 5 }
    } elseif ($x.ExitCode -eq -1073741515 -or $x.ExitCode -ge 0) { Check 'mail-app.exe of 0.1.4 starts without it' ($x.ExitCode -ge 0) "exit $($x.ExitCode)"; Log "   it ended by itself with $($x.ExitCode)" }
    else { Unsure 'mail-app.exe of 0.1.4 without the runtime' "it ended with $($x.ExitCode)" }
    EndMail $x
  }

  Log '=== 2. From 0.1.3 to 0.1.4'
  $p = "$w\p"; Install $p
  $r = Mail $p @('version'); Check '0.1.3 runs with the runtime beside it' ($r.said -match '0\.1\.3') $r.said
  $r = Mail $p @('import', '--account', 'work', '--address', 'me@example.test', (Letter 'first'), (Letter 'second')); Check 'mail is imported' ($r.code -eq 0) $r.said
  $r = Mail $p @('write', '--account', '1', '--to', 'bo@example.test', '--subject', 'olddraft', '--body', 'Before'); Check 'a draft is written' ($r.code -eq 0) $r.said
  [void](Mail $p @('update', '--check')); Log "   state: $(State $p)"
  Exact 'with 0.1.3' $p 'first,second' 'olddraft=Before' ''
  $sum = Hash "$p\data\mail.db"; $log3 = if (Test-Path "$p\data\mail.db-wal") { (Get-Item "$p\data\mail.db-wal").Length } else { 0 }
  Fetch $p; Choose $p 'mail'
  $r = Mail $p @('list'); Check 'the first start of 0.1.4 has the mail' ($r.said -match 'first' -and $r.said -match 'second') $r.said
  $s = State $p; $f = Files $p; Log "   state: $s"; Log "   files: $f"
  $r = Mail $p @('version', '--json'); Check '0.1.4 is used, with format 18, and has proved itself' ($r.said -match '0\.1\.4' -and $r.said -match '18' -and $s -notmatch 'trial') "$($r.said) $s"
  Check 'the copy is kept' ((Test-Path "$p\data\mail.db.kept") -and (Test-Path "$p\data\mail.db.kept.from")) $f
  if ($log3 -eq 0) { Check 'the copy is byte for byte the store from before' ((Hash "$p\data\mail.db.kept") -eq $sum) $f } else { Unsure 'whether the copy is the store from before' "the log had $log3 bytes" }
  Exact 'after the first update to 0.1.4' $p 'first,second' 'olddraft=Before' ''
  $a = (Get-Acl "$p\data\mail.db").Access | ForEach-Object { "$($_.IdentityReference)=$($_.FileSystemRights)" } | Sort-Object
  $b = (Get-Acl "$p\data\mail.db.kept").Access | ForEach-Object { "$($_.IdentityReference)=$($_.FileSystemRights)" } | Sort-Object
  Check 'the copy is open to nobody that the store is not open to' (($a -join ';') -eq ($b -join ';')) "store $($a -join ';') copy $($b -join ';')"

  Log '=== 3. It is used, and goes back with the copy'
  $r = Mail $p @('import', '--account', 'work', (Letter 'third')); Check 'mail that comes later' ($r.code -eq 0) $r.said
  $r = Mail $p @('write', '--account', '1', '--to', 'bo@example.test', '--subject', 'newdraft', '--body', 'After'); Check 'a draft that is written later' ($r.code -eq 0) $r.said
  Exact 'after use with 0.1.4' $p 'first,second,third' 'newdraft=After,olddraft=Before' ''
  $r = Mail $p @('search', 'third'); Check 'the search finds it' ($r.said -match 'third') $r.said
  $r = Mail $p @('update', 'back'); Check 'going back without the copy is refused' ($r.code -ne 0 -and $r.said -match 'update back copy') $r.said
  $r = Mail $p @('update', 'back', 'copy'); Check 'what is lost is said first' ($r.said -match 'This is lost') $r.said; [IO.File]::WriteAllText("$w\lost.txt", $r.said, $utf); Copy-Item "$w\lost.txt" "$src\lost.txt" -Force
  $day = ((Mail $p @('--json', 'update', 'back', 'copy')).said | ConvertFrom-Json).copy
  $r = Mail $p @('update', 'back', 'copy', '2000-01-01'); Check 'another day is refused' ($r.code -ne 0) $r.said
  $r = Mail $p @('update', 'back', 'copy', $day); Log "   state: $(State $p)"; Log "   files: $(Files $p)"
  # This command puts the copy back itself, so it is 0.1.4 that does it. The store that made way still has what came later. It is read in a copy.
  $way = "$p\data\mail.db.replaced-1"; New-Item -ItemType Directory "$w\way", "$w\way\data" | Out-Null; Copy-Item "$src\v014\*" "$w\way" -Recurse
  if (Test-Path $way) { Copy-Item $way "$w\way\data\mail.db"; if (Test-Path "$way-wal") { Copy-Item "$way-wal" "$w\way\data\mail.db-wal" } }
  $r = Mail "$w\way" @('list'); Check 'the store that made way for the copy is kept as mail.db.replaced-1, with what came later' ((Test-Path $way) -and $r.said -match 'third') "$($r.said) $(Files $p)"
  Exact 'in the store that made way' "$w\way" 'first,second,third' 'newdraft=After,olddraft=Before' ''
  Log 'NOT COVERED: an update that fails is ended by the installed program. 0.1.0 to 0.1.3 do not know the name mail.db.replaced-1, so what 0.1.4 and later do as the installed program is not shown here'
  $r = Mail $p @('version'); Check '0.1.3 is used again' ($r.said -match '0\.1\.3') $r.said
  $r = Mail $p @('list'); Check 'it has the mail from before, and not what came later' ($r.said -match 'first' -and $r.said -match 'second' -and $r.said -notmatch 'third') $r.said
  $r = Mail $p @('drafts'); Check 'it has the draft from before, and not the later one' ($r.said -match 'olddraft' -and $r.said -notmatch 'newdraft') $r.said
  Exact 'after going back to 0.1.3' $p 'first,second' 'olddraft=Before' ''
  $r = Mail $p @('import', '--account', 'work', (Letter 'fourth')); Check '0.1.3 can write in the store it got back' ($r.code -eq 0) $r.said
  Check 'the copy is gone' (-not (Test-Path "$p\data\mail.db.kept") -and -not (Test-Path "$p\data\mail.db.before")) (Files $p)

  Log '=== 4. Forward again'
  if (-not (Test-Path "$p\versions\0.1.4\mail.exe")) { Fetch $p }
  Choose $p 'mail'
  $r = Mail $p @('list'); Check 'the mail is there' ($r.said -match 'first' -and $r.said -match 'second' -and $r.said -match 'fourth') $r.said
  $r = Mail $p @('version'); Check '0.1.4 is used again' ($r.said -match '0\.1\.4') "$($r.said) $(State $p)"
  Check 'there is a new copy' (Test-Path "$p\data\mail.db.kept") (Files $p)
  $r = Mail $p @('drafts'); Check 'the draft is there' ($r.said -match 'olddraft') $r.said
  Exact 'after the second update to 0.1.4' $p 'first,fourth,second' 'olddraft=Before' ''

  Log '=== 4b. A message that waits to be sent, there and back'
  # The store was made with 0.1.3 before Windows began. Its account has a server that does not exist, there is no network, and the message leaves in 30 days.
  $leaves = [IO.File]::ReadAllText("$src\leaves.txt").Trim(); $m = "$w\m"; Install $m; Copy-Item "$src\queued.db" "$m\data\mail.db"
  $r = Mail $m @('version'); Check 'it begins with 0.1.3' ($r.said -match '0\.1\.3') $r.said
  Exact 'waiting, with 0.1.3' $m 'first,second' 'olddraft=Before' "queued=$leaves"
  [void](Mail $m @('update', '--check')); Fetch $m; Choose $m 'mail'; [void](Mail $m @('list'))
  $r = Mail $m @('version'); Check 'then it is 0.1.4' ($r.said -match '0\.1\.4') "$($r.said) $(State $m)"
  Exact 'waiting, after the first update to 0.1.4' $m 'first,second' 'olddraft=Before' "queued=$leaves"
  $r = Mail $m @('write', '--account', '1', '--to', 'bo@example.test', '--subject', 'newdraft', '--body', 'After'); Check 'a draft is written with 0.1.4' ($r.code -eq 0) $r.said
  $day = ((Mail $m @('--json', 'update', 'back', 'copy')).said | ConvertFrom-Json).copy
  $r = Mail $m @('update', 'back', 'copy', $day); $v = Mail $m @('version'); Check 'it goes back to 0.1.3 with the copy' ($r.code -eq 0 -and $v.said -match '0\.1\.3') "$($r.said) $($v.said) $(State $m)"
  # It can have been sent since the copy was made, so it may not wait any longer. It is a draft, and the owner decides.
  Exact 'waiting, after going back to 0.1.3' $m 'first,second' 'olddraft=Before,queued=Waits' ''
  if (-not (Test-Path "$m\versions\0.1.4\mail.exe")) { Fetch $m }
  Choose $m 'mail'; [void](Mail $m @('list')); $v = Mail $m @('version'); Check 'and forward to 0.1.4 again' ($v.said -match '0\.1\.4') "$($v.said) $(State $m)"
  Exact 'waiting, after the second update to 0.1.4' $m 'first,second' 'olddraft=Before,queued=Waits' ''

  Log '=== 5. A version whose files are damaged'
  $q = "$w\q"; Install $q
  [void](Mail $q @('import', '--account', 'work', '--address', 'me@example.test', (Letter 'fifth')))
  [void](Mail $q @('update', '--check')); Fetch $q; [IO.File]::AppendAllText("$q\versions\0.1.4\mail.exe", 'x'); Choose $q 'mail'
  $r = Mail $q @('list'); Check 'the mail is there' ($r.said -match 'fifth') $r.said
  $r = Mail $q @('version'); Check '0.1.3 is still used' ($r.said -match '0\.1\.3') "$($r.said) $(State $q)"

  Log '=== 7. No copy, or a damaged one'
  $c = "$w\c"; Install $c
  [void](Mail $c @('import', '--account', 'work', '--address', 'me@example.test', (Letter 'seventh')))
  [void](Mail $c @('update', '--check')); Fetch $c; Choose $c 'mail'; [void](Mail $c @('list'))
  $day = ((Mail $c @('--json', 'update', 'back', 'copy')).said | ConvertFrom-Json).copy
  Move-Item "$c\data\mail.db.kept" "$c\aside"
  $r = Mail $c @('update', 'back', 'copy', $day); Check 'without the copy it is refused' ($r.code -ne 0 -and $r.said -match 'no copy') $r.said
  [IO.File]::WriteAllText("$c\data\mail.db.kept", 'damaged')
  $r = Mail $c @('update', 'back', 'copy', $day); Check 'with a damaged copy it is refused' ($r.code -ne 0 -and $r.said -match 'damaged') $r.said
  $r = Mail $c @('version'); $l = Mail $c @('list'); Check 'and 0.1.4 goes on with its mail' ($r.said -match '0\.1\.4' -and $l.said -match 'seventh') "$($r.said) $(State $c)"
  Remove-Item "$c\data\mail.db.kept"; Move-Item "$c\aside" "$c\data\mail.db.kept"
  $r = Mail $c @('update', 'back', 'copy', $day); $v = Mail $c @('version'); $l = Mail $c @('list')
  Check 'with the right copy back in its place it works' ($r.code -eq 0 -and $v.said -match '0\.1\.3' -and $l.said -match 'seventh') "$($r.said) $($v.said) $($l.said)"

  Log '=== 8. No room for the copy'
  $d = $small; $f = "$w\f"; Install $f
  # A folder with a space and Danish letters in its name.
  $q = "$d\Min post $([char]0xE6)$([char]0xF8)$([char]0xE5)"; New-Item -ItemType Directory $q | Out-Null; $db = "$q\mail.db"
  function Small($list) { $r = Run "$f\mail.exe" (@('--store', $db) + $list); Log "   mail $($list -join ' ') -> $($r.code): $($r.said -replace '\s+', ' ')"; return $r }
  $big = Letter 'eighth'; [IO.File]::AppendAllText($big, (("word" + 'x' * 60 + "`r`n") * 60000), $utf)
  $r = Small @('import', '--account', 'work', '--address', 'me@example.test', $big); Check 'mail on the small disk' ($r.code -eq 0) $r.said
  [void](Small @('update', '--check')); Fetch $f
  $size = (Get-Item $db).Length; $free = (Get-PSDrive $d.Substring(0, 1)).Free; $fill = [int64]($free - $size / 2)
  if ($fill -gt 0) { $o = [IO.File]::Create("$d\fill"); $o.Write((New-Object byte[] $fill), 0, $fill); $o.Close() }
  Log "   the store has $size bytes, and there is room for $((Get-PSDrive $d.Substring(0, 1)).Free)"
  # How the versions until 0.1.3 and the first draft of 0.1.4 asked how much is free, and how it is asked now.
  Add-Type -Namespace Disk -Name Free -MemberDefinition '[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] public static extern bool GetDiskFreeSpaceExW(string folder, out ulong mine, IntPtr all, IntPtr total);'
  [uint64]$n1 = 0; [uint64]$n2 = 0; $byfile = [Disk.Free]::GetDiskFreeSpaceExW($db, [ref]$n1, [IntPtr]::Zero, [IntPtr]::Zero); $byfolder = [Disk.Free]::GetDiskFreeSpaceExW("$q\", [ref]$n2, [IntPtr]::Zero, [IntPtr]::Zero)
  Check 'Windows does not say how much is free for a file, and does for its folder' (-not $byfile -and $byfolder -and $n2 -gt 0) "file=$byfile folder=$byfolder $n2"
  $before = (Hash $db)
  Choose $f 'mail'
  # This only tries the new version. A command that reads the mail also writes in the audit log of the store, so it comes after the sum.
  $said = (Small @('update', 'try')).said; $after = (Hash $db); $wal = if (Test-Path "$db-wal") { (Get-Item "$db-wal").Length } else { 0 }
  $r = Small @('version'); Check '0.1.3 is used, because nothing may change without a copy' ($r.said -match '0\.1\.3') "$($r.said) $(State $f)"
  Check '0.1.4 is not tried again by itself, and says what is missing' ($said -match 'needs [0-9.]+ GB of free room to copy your mail first, and [0-9.]+ GB of it is missing' -and (State $f) -match 'bad 0\.1\.4' -and (State $f) -notmatch 'trial') "$said $(State $f)"
  Check 'the store is byte for byte the same' ($before -eq $after -and $wal -eq 0) "log=$wal"
  Check 'nothing half is left' (-not (Test-Path "$db.before") -and -not (Test-Path "$db.before.new") -and -not (Test-Path "$db.kept") -and -not (Test-Path "$db.original*")) ((Get-ChildItem $q -Force -ErrorAction SilentlyContinue | ForEach-Object { "$($_.Name)=$($_.Length)" }) -join ' ')
  $r = Small @('list'); Check 'the mail is there although the copy could not be made' ($r.said -match 'eighth') "$($r.code) $($r.said)"
  # The same version unpacked by hand, as the text says, copies the store too, and changes nothing without room.
  $n = "$w\byhand"; Copy-Item "$src\v014" $n -Recurse; $before = (Hash $db)
  $r = Run "$n\mail.exe" @('--store', $db, 'list'); Check 'installed by hand without room it changes nothing' ($r.code -ne 0 -and $r.said -match 'no room' -and $before -eq (Hash $db)) $r.said
  Remove-Item "$d\fill"; Copy-Item $db "$w\eighth.db"
  $r = Run "$n\mail.exe" @('--store', $db, 'list'); $c = @(Get-ChildItem $q -Filter 'mail.db.original-*' -File | Where-Object { $_.Name -notmatch 'seen$' })
  Check 'installed by hand with room it copies the store first' ($r.said -match 'eighth' -and $c.Count -eq 1 -and (Hash $c[0].FullName) -eq $before -and (Hash $db) -ne $before) "$($r.said) $($c.Count)"
  EndMail $null; Get-ChildItem $q -Filter 'mail.db*' -File | Remove-Item -Force; Copy-Item "$w\eighth.db" $db
  Choose $f 'mail'
  $r = Small @('list'); $x = Small @('version'); Check 'with room it becomes 0.1.4, with the mail' ($r.said -match 'eighth' -and $x.said -match '0\.1\.4') "$($r.said) $($x.said) $(State $f)"

  Log '=== 6. The window tries the new version'
  $env:LOCALAPPDATA = "$w\local"; $g = "$w\g"; Install $g; New-Item -ItemType Directory $env:LOCALAPPDATA | Out-Null
  # Without --store, as somebody who starts the window.
  $r = Run "$g\mail.exe" @('import', '--account', 'work', '--address', 'me@example.test', (Letter 'sixth')); Log "   import -> $($r.code) $($r.said)"
  [void](Run "$g\mail.exe" @('update', '--check')); Fetch $g; Choose $g 'app'
  $x = Start-Process "$g\mail-app.exe" -PassThru; $h = $x.Handle
  for ($i = 0; $i -lt 180 -and (State $g) -match 'trial'; $i++) { Start-Sleep 1 }
  $s = State $g; Log "   after $i s: $s, runs: $(-not $x.HasExited)"
  $became = $s -match 'now 0\.1\.4' -and $s -notmatch 'trial'
  Get-Process mail-app -ErrorAction SilentlyContinue | ForEach-Object { [void]$_.CloseMainWindow() }; Start-Sleep 6
  EndMail $x
  # A version by itself, without a trial and with a store of its own: whether it gets a window here and still has it after ten seconds, and how it ended.
  function Opens($name, $from) {
    $o = "$w\opens$name"; New-Item -ItemType Directory $o, "$o\data" | Out-Null; Copy-Item "$from\*" $o -Recurse; Copy-Item "$src\vc\vcruntime140.dll" $o
    $y = Start-Process "$o\mail-app.exe" -ArgumentList "`"$o\data\mail.db`"" -PassThru -RedirectStandardError "$o\said.txt"; $h = $y.Handle; $has = $false
    for ($n = 0; $n -lt 90 -and -not $has -and -not $y.HasExited; $n++) { Start-Sleep 1; try { $y.Refresh(); $has = $y.MainWindowHandle -ne [IntPtr]::Zero } catch { } }
    if ($has) { Start-Sleep 10 }; $keeps = $has -and -not $y.HasExited
    $code = if ($y.HasExited) { $y.ExitCode } else { 'none' }; EndMail $y
    return @{ window = $keeps; began = $code -ne -1073741515; text = "$name had a window: $has, and kept it: $keeps, after $n s, exit $code, and said: $((Peek "$o\said.txt") -replace '\s+', ' ')" }
  }
  if ($became) { Check 'the window has become 0.1.4' $true } elseif ($s -match 'trial') { Unsure 'the window' "0.1.4 was still on trial after $i s. $s" } else {
    # 0.1.4 was given up. That is only the fault of this machine when 0.1.3, which is known to work, cannot open a window here either.
    $was = Opens '0.1.3' "$src\v013"; $new = Opens '0.1.4' "$src\v014"
    if (-not $was.window -and -not $new.window -and $was.began -and $new.began) { Log "RESULT NOT TRIED the window: no version can open one in this machine. $($was.text). $($new.text). $s" }
    else { Check 'the window has become 0.1.4' $false "$($was.text). $($new.text). $s" }
  }
  $r = Run "$g\mail.exe" @('list'); Check 'the mail is there after the window' ($r.said -match 'sixth') "$($r.code) $($r.said)"
  Log "DONE, $script:bad failed"
} catch { Log "RESULT UNDECIDED, a fault in the script: $_ $($_.ScriptStackTrace)" }
Off
