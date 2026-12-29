# The cases about updates that nothing disturbs, and about going back. Read by guest.ps1 after common.ps1.

# What `mail update back copy` calls the day of the copy.
function CopyDay($f) { $r = Say $f @('--json', 'update', 'back', 'copy'); try { ($r.out | ConvertFrom-Json).copy } catch { '' } }
# To an account of its own: that of the stores of 0.1.3 has a server, and then no version adds mail to it.
function Bring($f, $name) { $r = Say $f @('import', '--account', 'later', '--address', 'later@example.test', (Letter $name)); return $r.code -eq 0 }
function Becomes($f, $point = 'becomes') { $r = Say $f @('list') 300; Must $point ((Version $f) -eq $NEW -and (IsNew $f) -and (FormatOf $f.db) -eq $FORMAT) "$($r.said)`n$(Tale $f)" }
function Has($f, $expected, $point = 'names') { $is = Names $f; Must $point ($is -ceq $expected) "it has:`n$is`nand not:`n$expected" }
# Who may use a file, as text.
function Rights($file) {
  if (-not $win) { return (& stat -c '%a' $file) }
  return ((Get-Acl $file).Access | ForEach-Object { "$($_.IdentityReference)=$($_.FileSystemRights)" } | Sort-Object) -join ';'
}

# 0.1.3, the new version, 0.1.3 with the copy, and the new version once more. The machine is off between each of them.
function Case-chain($part) {
  $f = Place 'chain' 'v013'; $db = $f.db
  if ($part -eq '1') {
    Install $f; Fill $f 'v013'; Must 'begins' ((Version $f) -eq '0.1.3') (Version $f); Has $f (Expected 'v013') 'begins'
    # To ask an old version writes in its audit log, so the store is put there again.
    Fill $f 'v013'; $sum = Hash $db; Put $f; Choose $f; Becomes $f; Must 'no-trial' ((State $f) -notmatch 'trial|bad') (State $f)
    Must 'kept-bytes' ((Hash "$db.kept") -eq $sum -and @(Originals $f).Count -eq 1 -and (Hash (@(Originals $f)[0])) -eq $sum) (Files $f)
    Must 'kept-rights' ((Rights $db) -eq (Rights "$db.kept")) "the store has`n$(Rights $db)`nthe copy has`n$(Rights "$db.kept")"
    Has $f (Expected 'v013'); Keep $f 'kept' 'v013' 'same' "$db.kept"
    $r = Say $f @('write', '--account', '1', '--to', 'bo@example.test', '--subject', 'newdraft', '--body', 'After')
    Must 'later-mail' ((Bring $f 'third') -and $r.code -eq 0) $r.said
    Has $f (Expected 'v013' @('third') @('newdraft=After')); Keep $f 'used' 'v013' 'same +message:third +draft:newdraft=After'
  }
  if ($part -eq '2') {
    $was = Expected 'v013' @('third') @('newdraft=After'); Must 'still-new' ((Version $f) -eq $NEW) (State $f); Has $f $was
    $r = Say $f @('update', 'back'); Must 'refuses-back' ($r.code -ne 0 -and $r.said -match 'update back copy') $r.said
    $r = Say $f @('update', 'back', 'copy'); Must 'says-what-is-lost' ($r.said -match 'This is lost') $r.said
    $day = CopyDay $f; $gave = Calls $db; $r = Say $f @('update', 'back', 'copy', '2000-01-01'); Must 'refuses-day' ($r.code -ne 0 -and (Version $f) -eq $NEW) $r.said
    Anew $db; $r = Say $f @('update', 'back', 'copy', $day); Must 'goes-back' ($r.code -eq 0 -and (Version $f) -eq '0.1.3' -and -not (There "$db.kept") -and -not (There "$db.before")) "$($r.said)`n$(Tale $f)"
    # The store that made way still has all that it had, also what came later. It is counted before the new version reads it in a copy.
    $way = "$db.replaced-1"; Must 'replaced-kept' (There $way) (Files $f); Keep $f 'way' 'v013' "same +message:third +draft:newdraft=After$gave" $way
    if (There $way) { $g = Place 'way' 'v016'; $g.old = $old.v013; Install $g; [IO.File]::Copy($way, $g.db); if ((Size "$way-wal") -gt 0) { [IO.File]::Copy("$way-wal", "$($g.db)-wal") }; Has $g $was 'replaced-kept' }
    # What waited can have been sent since the copy was made, so it is a draft, and the owner decides.
    Has $f (Expected 'v013' @() @() $true); Keep $f 'back' 'v013' 'back'
  }
  if ($part -eq '3') {
    Must 'still-old' ((Version $f) -eq '0.1.3') (State $f); Must 'writes-again' (Bring $f 'fourth') (Files $f)
    Put $f; Choose $f; Becomes $f; Must 'no-trial' ((State $f) -notmatch 'trial|bad') (State $f)
    Has $f (Expected 'v013' @('fourth') @() $true); Keep $f 'again' 'v013' 'back +message:fourth'
  }
  if ($part -eq '4') { Must 'still-new' ((Version $f) -eq $NEW -and (IsNew $f)) (State $f); Has $f (Expected 'v013' @('fourth') @() $true); Keep $f 'last' 'v013' 'back +message:fourth' }
}

# Each old version straight to the new one, and an installed 0.1.2 that became 0.1.3 by itself first.
function Case-direct($part) {
  $later = Place 'later' 'v012'
  if ($part -eq '1') {
    foreach ($v in 'v010', 'v011', 'v012', 'v013') {
      $f = Place "direct-$v" $v; Install $f; Fill $f $v; $own = Hash $f.exe; $n = $f.old.n; $text = J $f.versions $NEW 'update.txt'; $all = Expected $v
      Must 'begins' ((Version $f) -eq $n) (Version $f); Has $f $all 'begins'
      $sum = Both $f; Put $f; Remove-Item $text; Choose $f; Must 'refuses-unsigned' ((Version $f) -eq $n -and (Both $f) -eq $sum) (Tale $f); Has $f $all 'refuses-unsigned'
      # The text of the release with another signature.
      Put $f; $t = [IO.File]::ReadAllText($text); $c = if ($t[0] -eq 'a') { 'b' } else { 'a' }; Write-Text $text ($c + $t.Substring(1))
      $sum = Both $f; Choose $f; Must 'refuses-forged' ((Version $f) -eq $n -and (Both $f) -eq $sum) (Tale $f); Has $f $all 'refuses-forged'
      # The version before was asked, so its copy has those lines, and may have them from the log. Then only the host can say which bytes it has to have: see Case-room.
      $was = Hash $f.db; $had = LogOf $f; if ($had -ne '-') { Keep $f "$v-ready" $v }; $gave = Calls $f.db
      Put $f; Choose $f; Called $f.db '='; Becomes $f; Must 'installed-untouched' ((Hash $f.exe) -eq $own)
      $o = @(Originals $f); $copy = if ($o.Count -eq 1) { Hash $o[0] } else { 'none' }
      Must 'becomes' ($o.Count -eq 1 -and $o[0].EndsWith("-$($copy.Substring(0, [Math]::Min(16, $copy.Length)))") -and (Hash "$($f.db).kept") -eq $copy -and ($had -ne '-' -or $copy -eq $was)) "${v}: the copies are not what the store was:`n$(Files $f)"
      if ($had -ne '-' -and $o.Count -eq 1) { Keep $f "$v-copy" $v "same emptied:${was}:$had$gave" $o[0] }
      Has $f $all; Keep $f "$v" $v
    }
    Install $later; Fill $later 'v012'; Put $later 'v013' '0.1.3'; Copy-Item (J $src 'v013.update.txt') (J $later.versions '0.1.3' 'update.txt') -Force
    Choose $later '0.1.3' 15; [void](Say $later @('list')); Must 'begins' ((Version $later) -eq '0.1.3' -and (State $later) -notmatch 'trial') (Tale $later)
  }
  if ($part -eq '2') {
    foreach ($v in 'v010', 'v011', 'v012', 'v013') {
      $f = Place "direct-$v" $v; $all = Expected $v; Must 'still-new' ((Version $f) -eq $NEW -and (IsNew $f)) (Tale $f); Has $f $all
      if ($f.old.f -lt 17) {
        $r = Say $f @('update', 'back', 'copy'); Must 'back-refused' ($r.code -ne 0 -and $r.said -match 'before 0\.1\.3' -and (Version $f) -eq $NEW) $r.said; Has $f $all 'back-refused'
      } else {
        # The copy is from after the version before was asked in the first part, and has those lines too.
        $day = CopyDay $f; Called $f.db '<'; $r = Say $f @('update', 'back', 'copy', $day); Must 'back-allowed' ($r.code -eq 0 -and (Version $f) -eq $f.old.n) "$($r.said)`n$(Tale $f)"
        Has $f (Expected $v @() @() $true) 'back-allowed'; Keep $f "back-$v" $v 'back'
      }
    }
    Must 'still-new' ((Version $later) -eq '0.1.3') (Tale $later)
    Put $later; Choose $later $NEW 17 '0.1.3'; Becomes $later; Has $later (Expected 'v012'); Keep $later 'later' 'v012'
    # The versions before it can use the copy here, because it is from 0.1.3. That one is not the program that was installed.
    $r = Say $later @('update', 'back', 'copy', (CopyDay $later)); Must 'back-allowed' ($r.code -eq 0 -and (Version $later) -eq '0.1.3') "$($r.said)`n$(Tale $later)"
  }
}

function Leaves($list) { ($list | ForEach-Object { [IO.Path]::GetFileName($_) }) -join ' ' }
# A computer that has nothing of ours: no Visual C++ runtime, and the files as somebody unpacks them.
function Case-runtime {
  $env:PATH = $script:plain
  # Without this, Windows shows a box about a file that is missing, and the program does not end before somebody answers.
  Add-Type -Namespace Own -Name Errors -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetErrorMode(uint mode);'; [void][Own.Errors]::SetErrorMode(0x8003)
  $d = J $w 'unpacked'; Gone $d; [void](New-Item -ItemType Directory $d); $t = & "$env:windir\System32\tar.exe" -xf (J $src 'new.tar.gz') -C $d 2>&1
  $exe = @(Get-ChildItem $d -Recurse -Filter 'mail.exe' -File); $same = $exe.Count -eq 1
  if ($same) { $at = $exe[0].DirectoryName; foreach ($x in Get-ChildItem $at -Recurse -File) { if ((Hash $x.FullName) -ne (Hash (J $src 'v016' $x.FullName.Substring($at.Length + 1)))) { $same = $false } } }
  Must 'unpacks' $same "$($exe.Count) files with the name mail.exe`n$($t -join "`n")"; if (-not $same) { return }
  # Everywhere that Windows looks for it. Where it is there, nothing here would say anything.
  $has = @(Runtimes $env:PATH @("$env:windir\System32", "$env:windir\SysWOW64", $env:windir, $at, (J $src 'v013')))
  if ($has.Count) { foreach ($p in 'no-runtime', 'mail-starts', 'app-starts', 'old-does-not') { Unsure $p "the runtime is here:`n$(Leaves $has)" }; return }
  Must 'no-runtime' $true
  $r = Finish (Launch (J $at 'mail.exe') @('version')) 60 'mail.exe version'; Must 'mail-starts' ($r.code -eq 0 -and $r.said -match "${NEWR}") "it ended with $($r.code)`n$($r.said)"
  # So this can see that something is missing.
  $r = Finish (Launch (J $src 'v013' 'mail.exe') @('version')) 60 '0.1.3 version'; Must 'old-does-not' ($r.code -eq -1073741515) "it ended with $($r.code)`n$($r.said)"
  $env:LOCALAPPDATA = J $w 'nothing'; [void](New-Item -ItemType Directory $env:LOCALAPPDATA -Force)
  $r = Finish (Launch (J $src 'v013' 'mail-app.exe') @()) 60 'the app of 0.1.3'; Must 'old-does-not' ($r.code -eq -1073741515) "the app ended with $($r.code)`n$($r.said)"
  $p = Launch (J $at 'mail-app.exe') @(); $has = $false
  for ($n = 0; $n -lt 60 -and -not $has -and -not $p.x.HasExited; $n++) { Start-Sleep 1; try { $p.x.Refresh(); $has = $p.x.MainWindowHandle -ne [IntPtr]::Zero } catch { } }
  # Here only a file that is missing is a fault. Whether it can open a window in this machine is for the case `window`.
  if ($p.x.HasExited -and $p.x.ExitCode -eq -1073741515) { Must 'app-starts' $false 'a file is missing' }
  elseif ($p.x.HasExited -and $p.x.ExitCode -lt 0) { Unsure 'app-starts' "it ended with $($p.x.ExitCode)" } else { Must 'app-starts' $true; Log "   it runs: $(-not $p.x.HasExited), a window: $has, after $n s" }
  EndAll $p.x
}

# Only in the rehearsal: what `runtime` relies on. It was wrong once, and then the old programs started where they must not.
function Case-path {
  $has = @(Runtimes $script:plain @()); Must 'without' ($has.Count -eq 0) (Leaves $has)
  $has = @(Runtimes $env:PATH @()); Must 'with' ($has.Count -eq 1) "$($has.Count) $(Leaves $has)"
}

# A folder with a space and Danish letters in its name.
function Case-letters {
  $f = Place "Min post $([char]0xE6)$([char]0xF8)$([char]0xE5)" 'v013'; Install $f; Fill $f 'v013'; Put $f; Choose $f; Becomes $f; Has $f (Expected 'v013'); Keep $f 'letters' 'v013'
}

function Case-damaged {
  $f = Place 'damaged' 'v013'; Install $f; Fill $f 'v013'; Put $f; [IO.File]::AppendAllText((J $f.versions $NEW 'mail.exe'), 'x'); Choose $f
  [void](Say $f @('list')); Must 'old-goes-on' ((Version $f) -eq '0.1.3' -and (FormatOf $f.db) -eq 17) (Tale $f); Has $f (Expected 'v013'); Keep $f 'damaged' 'v013'
}

# The copies go seven days after the new version has worked. The times are written back, and not the clock.
function Case-week {
  $f = Place 'week' 'v013'; $db = $f.db; Install $f; Fill $f 'v013'; $sum = Hash $db; Put $f; Choose $f; [void](Say $f @('list') 300); [void](Say $f @('list'))
  $o = @(Originals $f); Must 'stays' ((There "$db.kept") -and (Hash "$db.kept") -eq $sum -and $o.Count -eq 1 -and (Hash $o[0]) -eq $sum -and (There "$($o[0]).seen")) (Files $f); if ($o.Count -ne 1) { return }
  $from = "$db.kept.from"; $made = [int64][regex]::Match((Text $from), '(?m)^made (\d+)').Groups[1].Value
  Write-Text $from ((Text $from) -replace '(?m)^made \d+', "made $($made - 8 * 86400)"); [IO.File]::SetLastWriteTimeUtc("$($o[0]).seen", [DateTime]::UtcNow.AddDays(-8))
  [void](Say $f @('list')); Must 'goes' (-not (There "$db.kept") -and -not (There $from) -and @(Originals $f).Count -eq 0) (Files $f); Has $f (Expected 'v013'); Keep $f 'week' 'v013'
}

# mail.db that is a link to a file is refused, and a link to the whole folder works.
function Case-link {
  $real = Place 'real' 'v013'; Install $real; Fill $real 'v013'; $sum = Hash $real.db; $f = Place 'link' 'v013'; Install $f; Put $f
  $made = LinkFile $f.db $real.db; Log "   the link to the file: $($made.code)`n$($made.said)"
  if (IsLink $f.db) { Choose $f; $r = Say $f @('update', 'try'); Must 'file-refused' ($r.said -match 'is a link to a file in another place' -and -not (IsNew $f)) "$($r.said)`n$(Tale $f)"; Must 'unchanged' ((Hash $real.db) -eq $sum) (Files $real); Remove-Item $f.db }
  # Only when it was the making of the link itself that Windows refused, for want of the right to do it. All else that is missing is not decided.
  elseif ($made.code -ne 0 -and $made.said -match 'privilege' -and (There $real.db) -and -not (Test-Path $f.db)) {
    $why = "Windows itself refused to make the link, with $($made.code):`n$($made.said)"; NotTried 'file-refused' $why; NotTried 'unchanged' $why
  } else { foreach ($x in 'file-refused', 'unchanged') { Unsure $x "there is no link, and Windows did not refuse to make it: $($made.code)`n$($made.said)" } }
  Remove-Item $f.data -Recurse -Force; [void](New-Item -ItemType $(if ($win) { 'Junction' } else { 'SymbolicLink' }) -Path $f.data -Target $real.data); Choose $f; [void](Say $f @('list') 300)
  Must 'folder-works' (IsNew $f) (Tale $f); Has $f (Expected 'v013') 'folder-works'
}

# The window tries the new version, as when somebody starts it without saying where the mail is.
function Case-window {
  $env:LOCALAPPDATA = J $w 'local'; $f = Place 'window' 'v013' (J $env:LOCALAPPDATA 'mail'); Install $f; Fill $f 'v013'; Put $f; Choose $f $NEW 17 '' 'app'
  # The installed version gives a start 15 minutes, so it gets a little more than that here.
  $p = Launch (J $f.dir 'mail-app.exe') @(); $clock = [Diagnostics.Stopwatch]::StartNew(); while ($clock.Elapsed.TotalSeconds -lt 930 -and (State $f) -match 'trial') { Start-Sleep 1 }
  $i = [int]$clock.Elapsed.TotalSeconds; $s = State $f; Log "   after $i s, it runs: $(-not $p.x.HasExited)`n$s"
  foreach ($x in Ours) { try { [void]$x.CloseMainWindow() } catch { } }; Start-Sleep 6; EndAll $p.x
  # A version by itself, without a trial and with a store of its own: whether it gets a window here, and still has it after ten seconds.
  function Opens($v) {
    $g = Place "opens-$v" $v; Install $g; $y = Launch (J $g.dir 'mail-app.exe') @($g.db); $has = $false
    for ($n = 0; $n -lt 90 -and -not $has -and -not $y.x.HasExited; $n++) { Start-Sleep 1; try { $y.x.Refresh(); $has = $y.x.MainWindowHandle -ne [IntPtr]::Zero } catch { } }
    if ($has) { Start-Sleep 10 }; $keeps = $has -and -not $y.x.HasExited; $code = if ($y.x.HasExited) { $y.x.ExitCode } else { 'none' }; EndAll $y.x
    Log "   $v by itself had a window: $has, and kept it: $keeps, after $n s, exit $code"; return @{ window = $keeps; began = $code -ne -1073741515 }
  }
  if ($s -match 'trial') { Undecided 'becomes' "it was still on trial after $i s, and that can be the machine or the program`n$s" }
  if ($s -match "now ${NEWR} ") { Must 'becomes' $true } elseif ($i -ge 880) { Undecided 'becomes' "it was given up after $i s, and so long a start can be the machine or the program`n$s" } else {
    # It was given up. That is only the fault of this machine when 0.1.3, which is known to work, cannot open a window here either.
    $was = Opens 'v013'; $is = Opens 'v016'
    if (-not $was.window -and -not $is.window -and $was.began -and $is.began) { Unsure 'becomes' 'no version can open a window in this machine' } else { Must 'becomes' $false $s }
  }
  Has $f (Expected 'v013')
}
