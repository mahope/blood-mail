# The cases where something outside of the program is wrong. Read by guest.ps1 after common.ps1, kill.ps1 and update.ps1.

# Goes to the new version from where a case has ended, so that nothing is left that stops it.
function Forward($f, $store) {
  Unblock $f; if (-not (IsNew $f)) { Put $f; Choose $f }
  [void](Say $f @('list') 300); Must 'forward' (IsNew $f) (Tale $f); Has $f (Expected $store) 'forward'; Keep $f 'forward' $store
}

# Another program has a file open all the time, and lets others read and write it, but not remove or rename it.
function Case-held($what, $v) {
  $f = Place "held-$what-$v" $v; $db = $f.db; Install $f; Put $f; $store = if ($what -eq 'log') { "$v-kill-log" } else { $v }; $all = Expected $store
  $known = Undisturbed $f $store; if (-not $known) { return }
  # Both starts fail by themselves, and then the first is ended in the middle of it, which can leave more in the log.
  foreach ($how in 'fails', 'killed') {
    Fill $f $store; Put $f; Choose $f; if ($what -eq 'log' -or $what -eq 'before') { Block $f }
    $h = $null; $file = switch ($what) { 'log' { "$db-wal" } 'store' { $db } 'next' { "$db.next" } 'before' { "$db.before" } }
    try {
      if ($what -eq 'log' -or $what -eq 'store') { $h = Hold $file; if ($how -eq 'killed') { [void](KillAt $f (Sign $(if ($what -eq 'log') { 'swapped' } else { 'changed' })) 120 5) } }
      else {
        $most = Cap 300; $p = Launch $f.exe @('--store', $db, 'update', 'try'); [void]$p.x.Handle; $clock = [Diagnostics.Stopwatch]::StartNew()
        while (-not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) {
          if (-not $h -and (There $file)) { try { $h = Hold $file } catch { } }
          if ($h -and $how -eq 'killed') { [Threading.Thread]::Sleep(20); Strike $p.x (Inner $p.x); break }
          [Threading.Thread]::SpinWait(5000)
        }
        if ($how -eq 'fails') { [void](Finish $p 5 'update try') }
        # It can be there for a very short time only. Then there is nothing to look at in this round.
        if (-not $h) { Unsure 'forward' "$file was never seen, so it was not held"; EndAll; continue }
      }
      [void](UntilOver $f); Log "   while $what is held: $(Tale $f)"
      Must 'store-there' (There $db) (Tale $f); Must 'same-or-copied' (Safe $f $store $known) (Tale $f)
      # This is what went wrong with the method before: the log of the new store lay beside the old one.
      if ($what -eq 'log') { Must 'old-opens' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all 'old-opens' }
    } finally { LetGo $h }
    for ($n = 0; $n -lt 3; $n++) { [void](Say $f @('list')); if ((State $f) -notmatch ' trial | restore ') { break } }
    Has $f $all 'names-after'; Must 'store-there' (There $db) (Tale $f); Keep $f "$how-after" $store; Forward $f $store
  }
}

# Nothing can read the store after the swap: before the second start (early), or after the last one (late).
function Case-unreadable($when, $v) {
  $f = Place "unreadable-$when-$v" $v; $db = $f.db; Install $f; Put $f; $all = Expected $v; $known = Undisturbed $f $v; if (-not $known) { return }
  $met = $false
  for ($n = 0; $n -lt 20 -and -not $met; $n++) { Fill $f $v; Choose $f; Block $f; [void](KillAt $f (Sign 'swapped') 120 0 $(if ($n -ge 4) { Holder $f 'swapped' })); $met = (State $f) -match ' trial 1 ' -and (Step $f) -eq 'swapped' }
  if (-not $met) { Unsure 'by-hand' "it was never ended after the swap in the first start: $(Tale $f)"; return }
  # Not earlier: until the swap .before is another name of the same file, and would be spoiled too.
  $junk = New-Object byte[] 16384; for ($i = 0; $i -lt $junk.Length; $i++) { $junk[$i] = 90 }
  $s = [IO.File]::Open($db, 'Open', 'Write', 'None'); $s.Write($junk, 0, $junk.Length); $s.Close()
  foreach ($e in '-wal', '-shm') { if (There "$db$e") { Remove-Item "$db$e" -Force } }
  $spoiled = Hash $db; if ((Hash "$db.before") -ne $known.sum) { throw "the copy was spoiled by this script: $(Files $f)" }
  if ($when -eq 'early') {
    $told = ''; for ($n = 0; $n -lt 3; $n++) { $told += (Say $f @('list')).said }
    Must 'says-so' ($told -match 'cannot read your mail, and has put nothing in its place') $told
    Must 'left-alone' ((Hash $db) -eq $spoiled -and (Hash "$db.before") -eq $known.sum -and -not (There "$db.damaged")) (Tale $f)
  } else {
    Write-Text $f.state ((Text $f.state) -replace '(?m)^trial 1 ', 'trial 2 '); $told = ''
    for ($n = 0; $n -lt 3; $n++) { $told += (Say $f @('list')).said }
    # The installed version is older than the new rule. It uses the copy, and nothing may be gone after it.
    Must 'copy-is-used' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all 'copy-is-used'; Must 'damaged-kept' ((Hash "$db.damaged") -eq $spoiled) (Files $f); Keep $f 'used' $v
  }
  $whole = @(Originals $f | Where-Object { (Hash $_) -eq $known.sum }); Must 'extra-copy' ($whole.Count -eq 1) (Files $f); if ($whole.Count -ne 1) { return }
  # By hand, as the notes say it.
  EndAll; $away = J $f.dir 'away'; [void](New-Item -ItemType Directory $away); foreach ($e in '', '-wal', '-shm') { if (There "$db$e") { Move-Item "$db$e" $away } }
  [IO.File]::Copy($whole[0], $db); $n = Version $f; Must 'by-hand' ($n -eq $f.old.n) "$n $(Tale $f)"; Has $f $all 'by-hand'; Keep $f 'by-hand' $v
}

# No rights to write in the folder of the mail.
function Case-rights {
  $f = Place 'rights' 'v013'; Install $f; Put $f; Fill $f 'v013'; $sum = Hash $f.db; Choose $f
  [void](& icacls $f.data /inheritance:r /grant:r 'test:(OI)(CI)RX' /grant:r '*S-1-5-18:(OI)(CI)F' 2>&1); [void](& icacls $f.db /reset 2>&1)
  $can = $true; try { Write-Text (J $f.data 'x') 'x' } catch { $can = $false }; if ($can) { throw 'the folder can still be written in' }
  try { $r = Say $f @('update', 'try'); $r2 = Say $f @('update', 'try'); Must 'unchanged' ((Hash $f.db) -eq $sum -and -not (IsNew $f)) "$($r.said) $($r2.said) $(Tale $f)" }
  finally { [void](& icacls $f.data /grant:r 'test:(OI)(CI)F' 2>&1); [void](& icacls $f.db /reset 2>&1) }
  Has $f (Expected 'v013') 'names-after'; Forward $f 'v013'
}

$asks = '0\.1\.5 needs [\d.]+ GB of free room to copy your mail first, and [\d.]+ GB of it is missing'
# What it needs besides the store: so many copies, a fifth of one, and 67 MB.
function Needs($f, $copies) { $s = Size $f.db; return [int64]($copies * $s + $s / 5 + $SPARE) }
# What has to hold when there was too little room, and it was refused before anything was done.
function Refused($f, $r, $sum, $store) {
  $s = State $f; Must 'says-how-much' ($r.said -match $asks) "$($r.said) $s"; Must 'unchanged' ((Hash $f.db) -eq $sum) (Tale $f)
  $left = @(Get-ChildItem $f.data -Force | Where-Object { $_.Name -match '\.(before|next|original|kept)' } | ForEach-Object { $_.Name }); Must 'nothing-left' ($left.Count -eq 0) ($left -join ' ')
  Must 'goes-on' ((Version $f) -eq $f.old.n) $s; Has $f (Expected $store) 'goes-on'; Keep $f 'refused' $store
}

# Too little room, by an update and by hand, and then just enough.
function Case-room($v) {
  $top = Drive 'SMALL'; $f = Place "room-$v" $v (J $top 'data'); $store = "$v-kill"; $all = Expected $store; FreeRoom $top; Install $f; Put $f; Fill $f $store
  try {
    $sum = Hash $f.db; $needs = Needs $f 2; LeaveRoom $top ($needs - 16MB); Choose $f
    $r = Say $f @('update', 'try'); Refused $f $r $sum $store
    $r = Say $f @('list'); Must 'not-tried-again' ((State $f) -match 'bad 0\.1\.5' -and $r.said -notmatch $asks -and -not (There "$($f.db).next")) "$($r.said) $(Tale $f)"
    # The new version from a folder of its own, as somebody has unpacked it.
    $g = @{ name = 'by hand'; exe = (J $w "hand-$v" 'mail.exe'); db = $f.db; data = $f.data; state = $f.state; old = $f.old; v = $f.v }
    if (-not (Test-Path (J $w "hand-$v"))) { Copy-Item (J $src 'v015') (J $w "hand-$v") -Recurse }
    $r = Say $g @('list'); Must 'hand-refused' ($r.code -ne 0 -and (FormatOf $f.db) -eq $f.old.f) "$($r.code) $(Tale $f)"; Has $f $all 'hand-refused'
    Must 'hand-says' ($r.said -match 'It needs \d+ MB\. Nothing was changed') $r.said
    FreeRoom $top; LeaveRoom $top ($needs + 24MB)
    $r = Say $g @('list') 300; Must 'hand-works' ($r.code -eq 0 -and (FormatOf $f.db) -eq $FORMAT -and @(Originals $f).Count -eq 1) "$($r.said) $(Files $f)"
    $is = "$(Subjects $g 'list' 'threads') | $(Subjects $g 'drafts' 'drafts')"; Must 'hand-works' ($all.StartsWith("$is | ")) "it has: $is, and not: $all"; Keep $f 'hand' $store
    FreeRoom $top; Fill $f $store; LeaveRoom $top ($needs + 24MB); Put $f; Choose $f; $r = Say $f @('update', 'try') 300
    Must 'enough' ((IsNew $f) -and (FormatOf $f.db) -eq $FORMAT) "$($r.said) $(Tale $f)"; Has $f $all 'enough'; Keep $f 'enough' $store
  } finally { EndAll; FreeRoom $top; Remove-Item $f.data -Recurse -Force }
}

# Ended after the second copy was made, then the version before writes a draft, and then the update goes on. The second copy is old now, so there
# has to be one more, and the program asks for room again when .next is there already. Here there is room for the first question only.
function Case-again {
  $top = Drive 'SMALL'; $f = Place 'again' 'v013' (J $top 'data'); $db = $f.db; $store = 'v013-kill'; FreeRoom $top; Install $f; Put $f
  # 0.1.3 from another folder. The installed one would go on with the update before it writes.
  $g = @{ name = 'between'; exe = (J $src 'v013' 'mail.exe'); db = $db; data = $f.data; state = $f.state; old = $f.old; v = $f.v }
  function Draft($name) { return (Say $g @('write', '--account', '1', '--to', 'bo@example.test', '--subject', $name, '--body', 'Text')).code -eq 0 }
  try {
    # A draft can make the store longer, and then the first question is already for two copies. That depends on what was written before, so the
    # next try begins with one draft more.
    $met = $false; $early = @()
    for ($n = 0; $n -lt 8 -and -not $met; $n++) {
      Fill $f $store; if ($n -gt 0) { $early += "early$n" }; foreach ($x in $early) { [void](Draft $x) }
      Choose $f; [void](KillAt $f (Sign 'copying') 120); $o = @(Originals $f)
      $met = (Step $f) -eq 'copying' -and (State $f) -match ' trial 1 ' -and $o.Count -eq 1 -and (There "$db.original.sum") -and (Draft 'between') -and (Size $db) -eq (Size $o[0]) -and (Size "$db-wal") -le 0
    }
    if (-not $met) { Unsure 'asks-again' "it was never ended with a second copy that is as long as the store after the draft, in $n tries. $(Tale $f)"; return }
    $names = $early + 'between'; $all = Expected $store @() @($names | ForEach-Object { "$_=Text" }); $rule = "same$(($names | ForEach-Object { " +draft:$_=Text" }) -join '')"
    $sum = Hash $db; $first = Hash $o[0]
    # What was half done is the first thing that the next start removes, so it is not in the way of the count.
    foreach ($e in '', '-wal', '-shm', '.lock') { if (There "$db.next$e") { Remove-Item "$db.next$e" -Force } }
    LeaveRoom $top ([int64]((Needs $f 1) + (Size $db) / 2)); $r = Say $f @('update', 'try') 300
    Must 'asks-again' ($r.said -match 'there is no room to copy the mail first.* It needs \d+ MB\. Nothing was changed' -and $r.said -notmatch $asks) "$($r.said) $(Tale $f)"
    # The one that was ended and this one are the two starts that it gets, so it is given up at once, and not only refused.
    Must 'given-up' ((State $f) -match 'bad 0\.1\.5') (Tale $f); Must 'unchanged' ((Hash $db) -eq $sum -and (FormatOf $db) -eq $f.old.f) (Tale $f)
    $left = @('.next', '.next-wal', '.before', '.before.new', '.original.new', '.kept') | Where-Object { There "$db$_" }; Must 'nothing-left' (-not $left) (Tale $f)
    Must 'extra-copy' (@(Originals $f).Count -eq 1 -and (Hash $o[0]) -eq $first) (Files $f); Must 'goes-on' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all 'goes-on'; Keep $f 'refused' $store $rule
    # With room it works, and then there are two second copies: the old one, and one with the draft.
    FreeRoom $top; Choose $f; [void](Say $f @('list') 300); Must 'forward' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT -and @(Originals $f).Count -eq 2) (Tale $f)
    Has $f $all 'forward'; Keep $f 'forward' $store $rule
  } finally { EndAll; FreeRoom $top; Remove-Item $f.data -Recurse -Force }
}

# A disk where a file cannot have two names, so there are three copies.
function Case-exfat($part) {
  $top = Drive 'EXFAT'; $store = 'v013-kill'; $f = Place "exfat-$part" 'v013' (J $top 'data'); $db = $f.db; FreeRoom $top; Install $f; Put $f
  try {
    if ($win) { $kind = (New-Object IO.DriveInfo $top).DriveFormat; if ($kind -ne 'exFAT') { throw "the disk is $kind" } }
    # Room for two copies and not for three, also when a copy is less than 24 MB, as in the rehearsal.
    if ($part -eq 'short') { Fill $f $store; $sum = Hash $db; LeaveRoom $top ([int64]((Needs $f 2) + [Math]::Min(24MB, (Size $db) / 2))); Choose $f; $r = Say $f @('update', 'try'); Refused $f $r $sum $store }
    if ($part -eq 'enough') {
      Fill $f $store; $sum = Hash $db; LeaveRoom $top ((Needs $f 3) + 24MB); Choose $f; $r = Say $f @('update', 'try') 300; Must 'becomes' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT) "$($r.said) $(Tale $f)"
      Must 'three-copies' ((Hash "$db.kept") -eq $sum -and @(Originals $f | Where-Object { (Hash $_) -eq $sum }).Count -eq 1) (Files $f); Has $f (Expected $store); Keep $f 'enough' $store
    }
    if ($part -eq 'back') {
      Fill $f $store; $sum = Hash $db; Choose $f; Block $f; [void](UntilOver $f)
      Must 'back-bytes' ((Hash $db) -eq $sum -and (State $f) -match 'bad 0\.1\.5') (Tale $f); Has $f (Expected $store); Keep $f 'back' $store
    }
  } finally { EndAll; FreeRoom $top; Remove-Item $f.data -Recurse -Force }
}
