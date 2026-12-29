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
    Put $f; $h = $null; $hit = $false; $file = switch ($what) { 'log' { "$db-wal" } 'store' { $db } 'next' { "$db.next" } 'before' { "$db.before" } }
    try {
      # It can be there for a very short time only, or the update is over before it is ended. Then it is tried again.
      for ($n = 1; $n -le 6 -and -not $hit; $n++) {
        LetGo $h; $h = $null; EndAll; Fill $f $store; Choose $f; if ($what -eq 'log' -or $what -eq 'before') { Block $f }
        if ($what -eq 'log' -or $what -eq 'store') { $full = (Size $file) -gt 0; $h = Hold $file; $hit = if ($how -eq 'killed') { KillAt $f (Sign $(if ($what -eq 'log') { 'swapped' } else { 'changed' })) 120 5 } else { $true }; continue }
        $most = Cap 300; $p = Launch $f.exe @('--store', $db, 'update', 'try'); [void]$p.x.Handle; $clock = [Diagnostics.Stopwatch]::StartNew()
        while (-not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) {
          if (-not $h -and (There $file)) { try { $h = Hold $file } catch { } }
          if ($h -and $how -eq 'killed') { [Threading.Thread]::Sleep(20); $hit = -not $p.x.HasExited; Strike $p.x (Inner $p.x); $hit = $hit -and (State $f) -match ' trial [12] '; break }
          [Threading.Thread]::SpinWait(5000)
        }
        if ($how -eq 'fails') { [void](Finish $p 5 'update try'); $hit = [bool]$h }
      }
      if (-not $hit) { Unsure 'held' "$how, in $($n - 1) tries: $file was never held while the update ran, or that was not ended then`n$(Tale $f)"; EndAll; continue }
      [void](UntilOver $f); Log "   while $what is held:`n$(Tale $f)"
      # The other two were taken while the program worked with them. These were held from the start, so there has to be something that it could not do: the log
      # could not be removed, or the new one could not take the place of the store and was given up. That the log is there says nothing alone, because this script has it open. But it had
      # something in it, and only the program can have emptied it. In Windows an update that was given up has left no log at all when nobody had it open.
      $sign = switch ($what) { 'log' { $full -and (Size "$db-wal") -eq 0 -and ((IsNew $f) -or (State $f) -match " bad ${NEWR} ") } 'store' { -not (IsNew $f) -and (State $f) -match " bad ${NEWR} " } default { $true } }
      if (-not $sign) { Unsure 'held' "${how}: the $what was held, and nothing shows that it was in the way`n$(Tale $f)"; continue }
      Must 'held' $true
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
  for ($n = 0; $n -lt 20 -and -not $met; $n++) { Fill $f $v; Choose $f; Block $f; $hit = KillAt $f (Sign 'swapped') 120 0 $(if ($n -ge 4) { Holder $f 'swapped' }); $met = $hit -and (State $f) -match ' trial 1 ' -and (Step $f) -eq 'swapped' }
  if (-not $met) { Unsure 'by-hand' "it was never ended after the swap in the first start:`n$(Tale $f)"; return }
  # Not earlier: until the swap .before is another name of the same file, and would be spoiled too.
  $junk = New-Object byte[] 16384; for ($i = 0; $i -lt $junk.Length; $i++) { $junk[$i] = 90 }
  $s = [IO.File]::Open($db, 'Open', 'Write', 'None'); $s.Write($junk, 0, $junk.Length); $s.Close()
  foreach ($e in '-wal', '-shm') { if (There "$db$e") { Remove-Item "$db$e" -Force } }
  $spoiled = Hash $db; if ((Hash "$db.before") -ne $known.sum) { throw "the copy was spoiled by this script:`n$(Files $f)" }
  if ($when -eq 'early') {
    $told = ''; for ($n = 0; $n -lt 3; $n++) { $told += "$((Say $f @('list')).said)`n" }
    Must 'says-so' ($told -match 'cannot read your mail, and has put nothing in its place') $told
    Must 'left-alone' ((Hash $db) -eq $spoiled -and (Hash "$db.before") -eq $known.sum -and -not (There "$db.damaged")) (Tale $f)
  } else {
    Write-Text $f.state ((Text $f.state) -replace '(?m)^trial 1 ', 'trial 2 '); $told = ''
    for ($n = 0; $n -lt 3; $n++) { $told += "$((Say $f @('list')).said)`n" }
    # The installed version is older than the new rule. It uses the copy, and nothing may be gone after it.
    Must 'copy-is-used' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all 'copy-is-used'; Must 'damaged-kept' ((Hash "$db.damaged") -eq $spoiled) (Files $f); Keep $f 'used' $v
  }
  $whole = @(Originals $f | Where-Object { (Hash $_) -eq $known.sum }); Must 'extra-copy' ($whole.Count -eq 1) (Files $f); if ($whole.Count -ne 1) { return }
  # By hand, as the notes say it.
  EndAll; $away = J $f.dir 'away'; [void](New-Item -ItemType Directory $away); foreach ($e in '', '-wal', '-shm') { if (There "$db$e") { Move-Item "$db$e" $away } }
  [IO.File]::Copy($whole[0], $db); Anew $db; $n = Version $f; Must 'by-hand' ($n -eq $f.old.n) "$n`n$(Tale $f)"; Has $f $all 'by-hand'; Keep $f 'by-hand' $v
}

# No rights to write in the folder of the mail.
function Case-rights {
  $f = Place 'rights' 'v013'; Install $f; Put $f; Fill $f 'v013'; $sum = Hash $f.db; Choose $f
  [void](& icacls $f.data /inheritance:r /grant:r 'test:(OI)(CI)RX' /grant:r '*S-1-5-18:(OI)(CI)F' 2>&1); [void](& icacls $f.db /reset 2>&1)
  $can = $true; try { Write-Text (J $f.data 'x') 'x' } catch { $can = $false }; if ($can) { throw 'the folder can still be written in' }
  try { $r = Say $f @('update', 'try'); $r2 = Say $f @('update', 'try'); Must 'unchanged' ((Hash $f.db) -eq $sum -and -not (IsNew $f)) "$($r.said)`n$($r2.said)`n$(Tale $f)" }
  finally { [void](& icacls $f.data /grant:r 'test:(OI)(CI)F' 2>&1); [void](& icacls $f.db /reset 2>&1) }
  Has $f (Expected 'v013') 'names-after'; Forward $f 'v013'
}

# The end of a case on the small disk. After a fault or a doubt its files stay, and guest.ps1 moves them away before the next case.
function Over($f) { if (@($wrong.Values | Where-Object { $_ }).Count -eq 0) { Gone $f.data } }

$asks = "${NEWR} needs [\d.]+ GB of free room to copy your mail first, and [\d.]+ GB of it is missing"
# What it needs besides the store: so many copies, a fifth of one, and 67 MB.
function Needs($f, $copies) { $s = Size $f.db; return [int64]($copies * $s + $s / 5 + $SPARE) }
# What has to hold when there was too little room, and it was refused before anything was done.
function Refused($f, $r, $sum, $store) {
  $s = State $f; Must 'says-how-much' ($r.said -match $asks) "$($r.said)`n$s"; Must 'unchanged' ((Hash $f.db) -eq $sum) (Tale $f)
  $left = @(Get-ChildItem $f.data -Force | Where-Object { $_.Name -match '\.(before|next|original|kept)' } | ForEach-Object { $_.Name }); Must 'nothing-left' ($left.Count -eq 0) ($left -join ' ')
  Must 'goes-on' ((Version $f) -eq $f.old.n) $s; Has $f (Expected $store) 'goes-on'; Keep $f 'refused' $store
}

# Two starts that fail after the swap leave a whole copy behind that the new version has not noted, so that it asks for room for two more. That is the known
# fault P3 of 0.1.6: it says no more often than it has to. Here nothing of what the program leaves is removed, and what has to hold is that it says so before
# anything is done, that all of the mail is as it was, and that 0.1.3 goes on. That 0.1.3 sends too in this state is tried by rehearse/send.py on Linux,
# because it sends only from an account whose server it has talked to, and there is none in this machine.
function Case-leftover {
  $top = Drive 'SMALL'; $f = Place 'leftover' 'v013' (J $top 'data'); $db = $f.db; $store = 'v013-kill'; $all = Expected $store; FreeRoom $top; Install $f; Put $f
  $g = @{ name = 'by hand'; exe = (J $w 'hand-v013' 'mail.exe'); db = $db; data = $f.data; state = $f.state; old = $f.old; v = $f.v }
  if (-not (Test-Path (J $w 'hand-v013'))) { Copy-Item (J $src 'v016') (J $w 'hand-v013') -Recurse }
  try {
    Fill $f $store; $sum = Hash $db; $own = "$db.original-$($sum.Substring(0, 16))"; Choose $f; Block $f; [void](UntilOver $f); $s = State $f
    # Whether the copy that is left is whole, and the store is what it was. No version has been asked for mail yet, so the sum of the file has to be the same.
    function Same($point) { Must $point ((Hash $db) -eq $sum -and (Size "$db-wal") -le 0) (Tale $f); $o = @(Originals $f); Must 'leftover-kept' ($o.Count -eq 1 -and $o[0] -eq $own -and (Hash $own) -eq $sum) (Files $f) }
    Must 'given-up' ($s -match "bad ${NEWR}" -and (FormatOf $db) -eq $f.old.f) $s; Same 'back-bytes'
    if (There "$db.original.sum") { Unsure 'leftover-kept' "the copy is still noted, so this is another state than the one that is asked about`n$(Tale $f)"; return }
    Unblock $f; $one = Needs $f 1; $two = Needs $f 2; LeaveRoom $top ([int64]($one + (Size $db) / 2)); $free = Room $top
    Log "SEEN before the update by hand: $free bytes are free. With the copy that is there the new version needs $one, and without it $two"
    if ($free -lt $one -or $free -ge $two) { throw 'the room on the small disk is not what this case needs' }
    $r = Say $g @('list'); if ($r.code -ne 0) { Called $db '~list' }; $mb = if ($r.said -match 'It needs (\d+) MB\. Nothing was changed') { [int64]$Matches[1] } else { 0 }
    if ($r.code -eq 0) { Unsure 'hand-refused' "it was not refused, so the known fault P3 is not there`n$(Tale $f)"; return }
    Must 'hand-refused' ((FormatOf $db) -eq $f.old.f) (Tale $f); Must 'hand-says' ($mb -gt 0) $r.said; Same 'unchanged'
    if ($mb -eq [Math]::Floor($two / 1000000) + 1) { Log "KNOWN P3 $script:case $free bytes were free, and $one are enough with the copy of $(Size $own) bytes that is there. 0.1.6 asked for $mb MB, as if it was not there" }
    else { Unsure 'hand-says' "it asked for $mb MB, and that is not what the known fault P3 is" }
    # The same by the installed version.
    Put $f; Choose $f; $r = Say $f @('update', 'try'); Must 'says-how-much' ($r.said -match $asks) "$($r.said)`n$(State $f)"; Must 'given-up' ((State $f) -match "bad ${NEWR}") (Tale $f); Same 'unchanged'
    Keep $f 'refused' $store
    # 0.1.3 reads, searches and writes in this state.
    Must 'names' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all
    $r = Say $f @('search', 'killed4', '--json'); $found = @(try { ($r.out | ConvertFrom-Json).messages | ForEach-Object { $_.from_message.subject } } catch { })
    Must 'search' ($r.code -eq 0 -and $found.Count -eq 1 -and $found[0] -ceq 'killed4') "$($r.said)`n$($found -join ',')"
    $r = Say $f @('write', '--account', '1', '--to', 'bo@example.test', '--subject', 'between', '--body', 'Text'); $all = Expected $store @() @('between=Text'); $rule = 'same +draft:between=Text'
    Must 'writes' ($r.code -eq 0) $r.said; Has $f $all 'writes'; Keep $f 'used' $store $rule
    # With room it works by hand, and the copy that was left is still there.
    FreeRoom $top; $r = Say $g @('list') 300; Must 'hand-works' ($r.code -eq 0 -and (FormatOf $db) -eq $FORMAT) "$($r.said)`n$(Files $f)"
    $is = "$(Subjects $g 'list' 'threads') | $(Subjects $g 'drafts' 'drafts') | $(Subjects $g 'scheduled' 'scheduled')"; Must 'hand-works' ($is -ceq $all) "it has:`n$is`nand not:`n$all"
    Must 'leftover-kept' ((Hash $own) -eq $sum) (Files $f); Keep $f 'hand' $store $rule; Over $f
  } catch { Log "SEEN what ended it:`n$(Fault $_)"; throw } finally { EndAll; FreeRoom $top }
}

# Too little room, by an update and by hand, and then just enough.
function Case-room($v) {
  $top = Drive 'SMALL'; $f = Place "room-$v" $v (J $top 'data'); $store = "$v-kill"; $all = Expected $store; FreeRoom $top; Install $f; Put $f; Fill $f $store
  try {
    $sum = Hash $f.db; $needs = Needs $f 2; LeaveRoom $top ($needs - 16MB); Choose $f
    $r = Say $f @('update', 'try'); Refused $f $r $sum $store
    $r = Say $f @('list'); Must 'not-tried-again' ((State $f) -match "bad ${NEWR}" -and $r.said -notmatch $asks -and -not (There "$($f.db).next")) "$($r.said)`n$(Tale $f)"
    # The new version from a folder of its own, as somebody has unpacked it.
    $g = @{ name = 'by hand'; exe = (J $w "hand-$v" 'mail.exe'); db = $f.db; data = $f.data; state = $f.state; old = $f.old; v = $f.v }
    if (-not (Test-Path (J $w "hand-$v"))) { Copy-Item (J $src 'v016') (J $w "hand-$v") -Recurse }
    # The version before has been asked for mail since, so it is not the sum from the beginning. It has to be the same bytes right after it. But 0.1.0 and 0.1.1 leave what
    # they wrote in the log, and the new version writes the log in the store before it looks for room. There is no SQLite here to say which bytes that gives. So the
    # host gets both files as they are now, empties the log itself, and compares each byte: see `emptied` in count.py. The command that was refused may not leave a line.
    Keep $f 'hand-before' $store; $was = Hash $f.db; $had = LogOf $f
    $r = Say $g @('list'); if ($r.code -ne 0) { Called $f.db '~list' }
    Must 'hand-refused' ($r.code -ne 0 -and (FormatOf $f.db) -eq $f.old.f -and (Size "$($f.db)-wal") -le 0 -and ($had -ne '-' -or (Hash $f.db) -eq $was)) "it ended with $($r.code)`n$(Tale $f)"
    Keep $f 'hand-refused' $store "same emptied:${was}:$had"; Has $f $all 'hand-refused'
    Must 'hand-says' ($r.said -match 'It needs \d+ MB\. Nothing was changed') $r.said
    # The version before has been asked since, and that is a line in its audit log. So it is as before: with a log only the host can say which bytes the second copy has to
    # have. Here there has to be one, with the name of its own sum, and without a log it has to be the store.
    FreeRoom $top; LeaveRoom $top ($needs + 24MB); Keep $f 'hand-ready' $store; $was = Hash $f.db; $had = LogOf $f; $gave = Calls $f.db
    $r = Say $g @('list') 300; $o = @(Originals $f); $sum = if ($o.Count -eq 1) { Hash $o[0] } else { 'none' }
    Must 'hand-works' ($r.code -eq 0 -and (FormatOf $f.db) -eq $FORMAT -and $o.Count -eq 1 -and $o[0].EndsWith("-$($sum.Substring(0, [Math]::Min(16, $sum.Length)))") -and ($had -ne '-' -or $sum -eq $was)) "$($r.said)`n$(Files $f)"
    if ($o.Count -eq 1) { Keep $f 'hand-copy' $store "same emptied:${was}:$had$gave" $o[0] }
    $is = "$(Subjects $g 'list' 'threads') | $(Subjects $g 'drafts' 'drafts')"; Must 'hand-works' ($all.StartsWith("$is | ")) "it has:`n$is`nand not:`n$all"; Keep $f 'hand' $store
    FreeRoom $top; Fill $f $store; LeaveRoom $top ($needs + 24MB); Put $f; Choose $f; $r = Say $f @('update', 'try') 300
    Must 'enough' ((IsNew $f) -and (FormatOf $f.db) -eq $FORMAT) "$($r.said)`n$(Tale $f)"; Has $f $all 'enough'; Keep $f 'enough' $store; Over $f
  } catch { Log "SEEN what ended it:`n$(Fault $_)"; throw } finally { EndAll; FreeRoom $top }
}

# Ended after the second copy was made, then the version before writes a draft, and then the update goes on. The second copy is old now, so there
# has to be one more, and the program asks for room again when .next is there already. Here there is room for the first question only.
function Case-again {
  $top = Drive 'SMALL'; $f = Place 'again' 'v013' (J $top 'data'); $db = $f.db; $store = 'v013-kill-again'; FreeRoom $top; Install $f; Put $f
  # 0.1.3 from another folder. The installed one would go on with the update before it writes.
  $g = @{ name = 'between'; exe = (J $src 'v013' 'mail.exe'); db = $db; data = $f.data; state = $f.state; old = $f.old; v = $f.v }
  function Draft($name) { return (Say $g @('write', '--account', '1', '--to', 'bo@example.test', '--subject', $name, '--body', 'Text')).code -eq 0 }
  try {
    $met = $false
    for ($n = 0; $n -lt 10 -and -not $met; $n++) {
      Fill $f $store; Choose $f; $hit = KillAt $f (Sign 'copying') 120; $o = @(Originals $f)
      $met = $hit -and (Step $f) -eq 'copying' -and (State $f) -match ' trial 1 ' -and $o.Count -eq 1 -and (There "$db.original.sum")
    }
    if (-not $met) { Unsure 'asks-again' "it was never ended after the second copy, in $n tries`n$(Tale $f)"; return }
    # A draft that makes the store longer would make the first question one for two copies. This store has free pages for it. See stores.sh.
    if (-not (Draft 'between')) { throw "0.1.3 did not write the draft:`n$(Tale $f)" }
    if ((Size $db) -ne (Size $o[0]) -or (Size "$db-wal") -gt 0) { throw "the draft made the store longer, or is in its log:`n$(Tale $f)" }
    $all = Expected $store @() @('between=Text'); $rule = 'same +draft:between=Text'
    $sum = Hash $db; $first = Hash $o[0]
    # What was half done is the first thing that the next start removes, so it is not in the way of the count.
    foreach ($e in '', '-wal', '-shm', '.lock') { Gone "$db.next$e" }
    LeaveRoom $top ([int64]((Needs $f 1) + (Size $db) / 2)); $r = Say $f @('update', 'try') 300
    Must 'asks-again' ($r.said -match 'there is no room to copy the mail first.* It needs \d+ MB\. Nothing was changed' -and $r.said -notmatch $asks) "$($r.said)`n$(Tale $f)"
    # The one that was ended and this one are the two starts that it gets, so it is given up at once, and not only refused.
    Must 'given-up' ((State $f) -match "bad ${NEWR}") (Tale $f); Must 'unchanged' ((Hash $db) -eq $sum -and (FormatOf $db) -eq $f.old.f) (Tale $f)
    $left = @('.next', '.next-wal', '.before', '.before.new', '.original.new', '.kept') | Where-Object { There "$db$_" }; Must 'nothing-left' (-not $left) (Tale $f)
    Must 'extra-copy' (@(Originals $f).Count -eq 1 -and (Hash $o[0]) -eq $first) (Files $f); Must 'goes-on' ((Version $f) -eq $f.old.n) (Tale $f); Has $f $all 'goes-on'; Keep $f 'refused' $store $rule
    # With room it works, and then there are two second copies: the old one, and one with the draft.
    FreeRoom $top; $sum = Hash $db; Choose $f; [void](Say $f @('list') 300); $sums = @(Originals $f | ForEach-Object { Hash $_ })
    Must 'forward' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT -and $sums.Count -eq 2 -and $sums -contains $first -and $sums -contains $sum) (Tale $f)
    Has $f $all 'forward'; Keep $f 'forward' $store $rule; Over $f
  } catch { Log "SEEN what ended it:`n$(Fault $_)"; throw } finally { EndAll; FreeRoom $top }
}

# Only looked at: what 0.1.3 and the new version say about a store on exFAT. Windows says there that everybody owns each file, and own/own_win.c
# makes no store of a file that is not of the user. Nothing that is said here counts. See cases.txt.
function Case-owners {
  $top = Drive 'EXFAT'; if ($win) { Log "the disk is $((New-Object IO.DriveInfo $top).DriveFormat)" }
  foreach ($v in 'v013', 'v016') {
    $f = Place "owners-$v" $v (J $top "owners-$v"); Install $f; CopyFirm (J $src 'v013.db') $f.db; if ($win) { Log "the owner of the store is`n$((Get-Acl $f.db).Owner)" }
    $r = Say $f @('list') 40; Log "$v on this disk ended with $($r.code), and said:`n$($r.said)"
  }
}

# A disk where a file cannot have two names, so there are three copies. Only in the rehearsal, because no version uses a store on such a disk of
# Windows. See rehearse/three.txt.
function Case-exfat($part) {
  if ($win) { throw 'this is only for the rehearsal' }
  $top = Drive 'EXFAT'; $store = 'v013-kill'; $f = Place "exfat-$part" 'v013' (J $top 'data'); $db = $f.db; FreeRoom $top; Install $f; Put $f
  try {
    # Room for two copies and not for three, also when a copy is less than 24 MB, as in the rehearsal.
    if ($part -eq 'short') { Fill $f $store; $sum = Hash $db; LeaveRoom $top ([int64]((Needs $f 2) + [Math]::Min(24MB, (Size $db) / 2))); Choose $f; $r = Say $f @('update', 'try'); Refused $f $r $sum $store }
    if ($part -eq 'enough') {
      Fill $f $store; $sum = Hash $db; LeaveRoom $top ((Needs $f 3) + 24MB); Choose $f; $r = Say $f @('update', 'try') 300; Must 'becomes' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT) "$($r.said)`n$(Tale $f)"
      Must 'three-copies' ((Hash "$db.kept") -eq $sum -and @(Originals $f | Where-Object { (Hash $_) -eq $sum }).Count -eq 1) (Files $f); Has $f (Expected $store); Keep $f 'enough' $store
    }
    if ($part -eq 'back') {
      Fill $f $store; $sum = Hash $db; Choose $f; Block $f; [void](UntilOver $f)
      Must 'back-bytes' ((Hash $db) -eq $sum -and (State $f) -match "bad ${NEWR}") (Tale $f); Has $f (Expected $store); Keep $f 'back' $store
    }
    Over $f
  } catch { Log "SEEN what ended it:`n$(Fault $_)"; throw } finally { EndAll; FreeRoom $top }
}
