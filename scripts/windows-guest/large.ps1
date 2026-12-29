# A store of 7.36 GB, on a disk that is as slow as the host makes it. Read by guest.ps1 after common.ps1 and kill.ps1.
# To read all of it takes minutes on a slow disk, so its sum comes from the host, and nothing is read more often than it has to be.

# The host looks at this store where it is, in the next pause. Nothing here may change it before that.
function KeepThere($f, $label, $rule = 'same') {
  $line = "$script:case`t$label`t@SLOW:data/mail.db`t-`tbig`t$rule$(Calls $f.db)`n"
  $s = New-Object IO.FileStream (J (Drive 'OUT') 'list.txt'), ([IO.FileMode]::Append); try { $b = $utf.GetBytes($line); $s.Write($b, 0, $b.Length); $s.Flush($true) } finally { $s.Close() }
}

# The second copy of this store has a name from its sum. The new version leaves one behind when its work was done, and notes which one it goes on
# with while it is not. When this script puts the store from before back, nothing uses that copy any more, and there is no room for another beside it. So
# it goes, but only between two tries that have nothing to do with each other, only by its name and its sum, and it is said where it came from. What the
# program does with a copy that it left behind itself is for the case `leftover`, and nothing is removed there.
function OwnCopy($f, $sum) { "$($f.db).original-$($sum.Substring(0, 16))" }
function InUse($f, $sum) { ((Peek "$($f.db).original.sum") -split ' ')[0] -eq $sum }
function RemoveCopy($f, $sum, $from, $known = $false) {
  $own = OwnCopy $f $sum; foreach ($o in Originals $f) { if ($o -ne $own) { throw "there is a second copy that this trial did not cause:`n$(Files $f)" } }
  if (-not (There $own)) { return }
  $is = if ($known) { $sum } else { Hash $own }; if ($is -ne $sum) { throw "the second copy is not what its name says:`n$(Files $f)" }
  Log "SEEN a second copy is removed between two tries, with $(Size $own) bytes and the sum ${is}`n$from`n$([IO.Path]::GetFileName($own))"
  if ($env:GUEST_KEEPS -and -not $win) { return }
  Drop $own; foreach ($e in "$own.seen", "$own.lock", "$($f.db).original.sum") { if (There $e) { Remove-Item $e -Force } }
}
# What the new version will ask for in the store as it is now, and how much it will find, both said before each try. It uses a second copy only when it has
# noted it itself, and what a start before left half done goes first. .before is another name of the store, and takes no room. When there is too
# little, it was used up by this trial, and nothing that comes then says anything about the program. So all of it ends the first time. Only a trial of the program
# that goes on is another thing: with $goes what the program has left itself stays, and it is the program that has to say what it does then. Says whether there is room.
function Enough($f, $top, $sum, $n, $goes = $false) {
  $db = $f.db; $half = [int64]0; foreach ($e in '.original.new', '.next', '.next-wal') { $half += [Math]::Max([int64]0, [int64](Size "$db$e")) }
  $size = (Size $db) + [Math]::Max([int64]0, [int64](Size "$db-wal")); $copies = if ((FormatOf $db) -eq $FORMAT) { 0 } elseif ((InUse $f $sum) -and (Size (OwnCopy $f $sum)) -eq $size) { 1 } else { 2 }
  $most = if ($copies) { [int64]($copies * $size + $size / 5 + $SPARE) } else { 0 }
  $free = (RoomFor $top ($most - $half) 60) + $half
  Log "SEEN before try ${n}: $free bytes are free, and the new version asks for $most, which is room for $copies copies"
  if ($free -ge $most) { $script:ground = @{ top = $top; most = $most; beside = (Beside $f) - $half }; return $true }
  if ($goes -and @(Originals $f).Count -and -not (InUse $f $sum)) { Log 'SEEN the program was ended before it noted the copy that it made. The copy stays, and the program goes on from there'; return $false }
  throw "this trial left $free bytes free before try $n, and the new version asks for $most`n$(Files $f)"
}
# How many bytes the files beside the store have, with it. Until the store has the new format, .before is only another name of it, and takes no room.
function Beside($f) {
  $total = [int64]0; $is = (FormatOf $f.db) -eq $FORMAT
  foreach ($x in @(Get-ChildItem $f.data -Force -File -ErrorAction SilentlyContinue)) { if ($is -or $x.Name -notmatch '^mail\.db\.before(\.new)?$') { $total += $x.Length } }
  return $total
}
# There was room. So whatever says that there was not is a fault of the program. The new version writes its reason in the state and says it too, and one of
# them can be missing. So both are looked at. Only when the disk has less now than what `Enough` has seen, without what the files of the program take, somebody else has taken it.
function Granted($f, $said = '') {
  if ("$said`n$(State $f)" -notmatch "$asks|there is no room to copy the mail first") { Must 'room' $true; return }
  $need = [int64]($ground.most - ((Beside $f) - $ground.beside)); $free = RoomFor $ground.top $need 60
  if ($free -lt $need) { Undecided 'room' "something outside of the program has taken the room: $([Math]::Max([int64]0, $free)) bytes are free, and $need have to be`n$(Tale $f)" }
  Must 'room' $false "there was room, and it was refused`n$(Tale $f)"
}
# Whether everything is there that makes the known fault P3, before the program is started: the store from before, with all of its bytes and nothing in a log, beside it
# one whole copy of it with its right name, and nothing that notes that copy. Both are read, which takes less time than the update that is refused then.
function Unnoted($f, $sum) {
  $own = OwnCopy $f $sum; $o = @(Originals $f)
  return $o.Count -eq 1 -and $o[0] -eq $own -and -not (There "$($f.db).original.sum") -and (FormatOf $f.db) -eq $f.old.f -and (Size "$($f.db)-wal") -le 0 -and (Hash $own) -eq $sum -and (Hash $f.db) -eq $sum
}
# Whether the program refused for that reason and no other: it is given up, it says that there is too little room, and it asks for as much as two copies need,
# rounded up to a tenth of a GB as it does. The store is still the one from before, and the copy is where it was, with all of its bytes. The bytes of the store itself are not
# asked about here, because the version before answers after a refusal, and writes that in its log. The host counts all that is in it.
function IsP3($f, $sum, $said, $two) {
  $s = State $f; if ($s -notmatch " bad ${NEWR} " -or "$said`n$s" -notmatch $asks) { return $false }
  if (-not ("$said`n$s" -match "${NEWR} needs (\d+)\.(\d) GB of free room")) { return $false }
  $tenths = [int64]"$($Matches[1])$($Matches[2])"
  return $tenths -eq [Math]::Ceiling([double]$two / 100000000) -and (FormatOf $f.db) -eq $f.old.f -and (Size (OwnCopy $f $sum)) -eq (Size $f.db) -and (Hash (OwnCopy $f $sum)) -eq $sum
}

# The files that this trial and the program make beside the large store, by their whole names.
$beside = '', '-wal', '-shm', '-journal', '.lock', '.before', '.before.new', '.before.lock', '.kept', '.kept.from', '.next', '.next-wal', '.next-shm', '.next-journal', '.next.lock', '.original.new', '.original.sum' | ForEach-Object { "mail.db$_" }
# Before a case begins: removes the second copies that a case before it has noted as its own, by their name, size and sum. Says false when there is anything else:
# then nothing at all is touched. Nobody knows where that came from, so it is no known state to begin in, and the case is not begun.
# The program leaves an empty file with the name of the copy and .lock when it is ended while it has that open. It goes with a copy that was noted, and only by that name.
function Cleared($f) {
  $notes = @((Peek (J $w 'copies.txt')) -split "`n"); $ours = @(); $strange = 0
  foreach ($o in Originals $f) {
    $name = [IO.Path]::GetFileName($o); $n = Size $o; $is = Hash $o; $by = @($notes | Where-Object { $_ -and $_ -ceq "$(($_ -split "`t")[0])`t$name`t$n`t$is" } | ForEach-Object { ($_ -split "`t")[0] })
    if ($by.Count) { $ours += @{ file = $o; name = $name; size = $n; sum = $is; by = $by[0] } }
    else { $strange++; Log "SEEN a second copy stays where it is, because no case has noted it as its own, with $n bytes and the sum ${is}`n$name" }
  }
  $locks = @($ours | Where-Object { (Size "$($_.file).lock") -eq 0 } | ForEach-Object { "$($_.name).lock" })
  $known = $beside + $locks + @($ours | ForEach-Object { "$($_.name).seen" }) + @(Originals $f | ForEach-Object { [IO.Path]::GetFileName($_) })
  foreach ($x in @(Get-ChildItem $f.data -Force | Where-Object { $known -cnotcontains $_.Name })) { $strange++; Log "SEEN a file stays where it is, because nobody knows it, with $(Size $x.FullName) bytes:`n$($x.Name)" }
  if ($strange) { return $false }
  foreach ($c in $ours) { Log "SEEN a second copy is removed before a case begins, with $($c.size) bytes and the sum $($c.sum)`nit was left by the case $($c.by)`n$($c.name)"; Drop $c.file }
  foreach ($l in $locks) { Log "SEEN the empty lock of that copy is removed with it:`n$l"; Remove-Item (J $f.data $l) -Force }
  # What is there from now on was made in this case.
  [IO.File]::AppendAllText((J $w 'copies.txt'), "$script:case`tnothing`n", $utf); return $true
}
# Puts the large store there. In the middle of a case only the second copy of that case can be there, and RemoveCopy sees to its name and its sum.
function Load($f, $sum) {
  Install $f; Put $f; if (@(Originals $f).Count) { RemoveCopy $f $sum 'it was left by the tries before this one' }
  foreach ($x in $beside + @('.seen', '.lock' | ForEach-Object { "$([IO.Path]::GetFileName((OwnCopy $f $sum)))$_" })) { $x = J $f.data $x; if (Test-Path $x) { Drop $x } }
  $big = Size (J (Drive 'BIG') 'big.db'); $free = RoomFor (Drive 'SLOW') $big 120; if ($free -lt $big) { throw "this trial left $free bytes free before the store is put there, and it has $big`n$(Files $f)" }
  $clock = [Diagnostics.Stopwatch]::StartNew(); Noted $f.data 'big'; CopyFirm (J (Drive 'BIG') 'big.db') $f.db; Anew $f.db; Log "   $(Size $f.db) bytes were written in $([int]$clock.Elapsed.TotalSeconds) s"
}
# The drafts and what waits, exactly. The list shows only the latest of the messages, and count.py counts all of them.
function Few($f) { "$(Subjects $f 'drafts' 'drafts') | $(Subjects $f 'scheduled' 'scheduled')" }

function Case-large($part) {
  $top = Drive 'SLOW'; $f = Place 'large' 'v013' (J $top 'data'); $db = $f.db; $sum = (Text (J $src 'big.sum')).Trim(); $few = "olddraft=Before | queued=$((Text (J $src 'leaves.txt')).Trim())"
  if ((Test-Path $f.data) -and -not (Cleared $f)) { Unsure 'becomes' 'it was not begun, because there is something beside the store that no case has noted as its own'; return }
  if (-not (Test-Path $f.data)) { [IO.File]::AppendAllText((J $w 'copies.txt'), "$script:case`tnothing`n", $utf) }
  Load $f $sum; $size = Size $db; Log "=== a store of $size bytes, with $(Room $top) bytes free beside it"
  $over = @(if ($part -eq 'kill') { LargeKills $f $sum $top } else { LargeUpdate $f $sum $size $top ([int]$part) })[-1]
  # A disk that was too slow says nothing about the program. What is there is still counted.
  if (-not $over) { if (-not $wrong['becomes']) { Unsure 'becomes' "it was not done in its time`n$(Tale $f)" }; EndAll; KeepThere $f 'unfinished'; return }
  Must 'becomes' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT) (Tale $f); $is = Few $f; Must 'becomes' ($is -ceq $few) "it has:`n$is`nand not:`n$few"
  # Nothing uses it any more, and its log is a part of it.
  EndAll; KeepThere $f 'after'
}

# Ended at each step. The second copy stays from one time to the next while the new version still means to use it, as it does for somebody whose
# computer is turned off. Each try begins with room for what the new version asks for. All of it has 60 minutes, and after that one try and the last update, so that it ends by itself before the case is over.
# As long as the store is the one from before, all of it is read after each try. After the swap the copy is, once for each step.
# Says whether the last update was done.
function LargeKills($f, $sum, $top) {
  # One of 7 GB is ended about a second and a half later for each try, and a small one of the rehearsal at once.
  $db = $f.db; $reached = @{}; $size = Size $db; $part = [int]($size / 5MB); $clock = [Diagnostics.Stopwatch]::StartNew(); $try = 0; $from = 'nothing was tried before'
  foreach ($step in ($steps | Where-Object { $_ -ne 'emptied' })) {
    for ($n = 0; $n -lt 8 -and -not $reached[$step] -and $clock.Elapsed.TotalMinutes -lt 60; $n++) {
      # The store from before gets its name back, without another copy of 7 GB.
      if ((FormatOf $db) -eq $FORMAT) {
        $was = @("$db.before", "$db.kept") | Where-Object { (Size $_) -eq $size } | Select-Object -First 1
        if ($was) { Drop $db; [IO.File]::Move($was, $db); Anew $db } else { Load $f $sum }
      }
      foreach ($e in '.before', '.before.new', '.kept', '.kept.from', '.next', '.next-wal', '.next-shm', '.next.lock', '-wal', '-shm') { if (There "$db$e") { Drop "$db$e" } }
      # In the middle of a copy, and not at its beginning. The change itself is over in less than a second, also in a large store.
      $late = if ($step -eq 'second' -or $step -eq 'copying') { $part * ($n + 1) } else { 0 }
      if (There "$db.original.new") { Drop "$db.original.new" }
      # For the rehearsal: a copy that nobody notes is there, and RemoveCopy leaves it.
      if ($env:GUEST_KEEPS -and -not $win -and $step -eq 'changing' -and (There "$db.original.sum")) { Remove-Item "$db.original.sum" -Force }
      if ($step -eq 'second' -or -not (InUse $f $sum)) { RemoveCopy $f $sum $from }
      $try++; [void](Enough $f $top $sum $try)
      $holder = if ($n -ge 1) { Holder $f $step } else { $null }; Choose $f; $hit = KillAt $f (Sign $step) 600 $late $holder $null $true; $at = Step $f; $form = FormatOf $db
      Log "   wanted $step, ended at ${at}:`n$(Tale $f)"; $from = "${NEW} made it in try $try or before, and that was ended at $at"
      $said = ''; if ($heard) { $said = $heard.said; if (-not $hit) { Log "   $($f.name): mail update try -> $($heard.code):`n$said" } }; Granted $f $said
      Must 'store-there' (There $db) (Tale $f); if (-not (There $db)) { throw 'the store is gone, so nothing more can be tried with it' }
      if (-not $reached[$at] -and $steps -contains $at) {
        $whole = if ($form -eq $f.old.f) { (Hash $db) -eq $sum -and (Size "$db-wal") -le 0 } else { [bool](WholeCopy $f $sum) }
        Must 'same-or-copied' $whole "$at`n$(Tale $f)"
      } elseif ($form -eq $f.old.f) { Must 'same-or-copied' ((Hash $db) -eq $sum -and (Size "$db-wal") -le 0) "$at`n$(Tale $f)" }
      # Only an update that was ended has reached a step.
      if ($hit) { $reached[$at] = 1 + [int]$reached[$at] }
    }
    if ($reached[$step]) { Must "step-$step" $true } else { Unsure "step-$step" "it was never ended there in $n tries, $([int]$clock.Elapsed.TotalMinutes) minutes after the first of all" }
  }
  # For the rehearsal: ended after the second copy was made, and before that was noted.
  if ($env:GUEST_ORPHAN -and -not $win) { Load $f $sum; Choose $f; [void](KillAt $f (Sign 'copying') 600 0 $null $null $true); Remove-Item "$db.original.sum" -Force }
  # As it was ended last, the update goes on, and nothing of what the program has left is touched. Only when that was given up, or was over, it begins once more.
  $anew = (State $f) -notmatch ' trial '; if ($anew) { Choose $f }
  # Two starts are all that it gets, and what we held can have used one of them. The last update has to have one left. When nothing was held, it
  # is the program that has used both, and nothing is done about it.
  if ($holder -and (State $f) -match ' trial 2 ') {
    Log "   $($holder.file) was held, and that made a start fail. It is given back`n$(Tale $f)"
    Write-Text $f.state ((Text $f.state) -replace '(?m)^trial 2 ', 'trial 1 ')
  }
  if ($anew -and (FormatOf $db) -ne $FORMAT -and -not (InUse $f $sum)) { RemoveCopy $f $sum $from }
  $room = Enough $f $top $sum ($try + 1) (-not $anew); $two = Needs $f 2; $bare = -not $room -and (Unnoted $f $sum); $said = ''
  $p = Launch $f.exe @('--store', $db, 'list'); [void]$p.x.Handle; $done = $p.x.WaitForExit((Cap 900) * 1000)
  if ($done) { $r = Finish $p 5 'the last update of the large store'; $said = $r.said; if (-not (IsNew $f)) { Log "   $($f.name): mail list -> $($r.code):`n$said" } } else { EndAll $p.x }
  # Without room it may be refused, but only for the known fault, and that has to be shown. Whatever else it says or does is a fault of the program.
  if ($room) { Granted $f $said }
  elseif ($bare -and (IsP3 $f $sum $said $two)) { Unsure 'becomes' "it was refused, because a copy that it did not note is there: the known fault P3`n$(Tale $f)"; return $false }
  elseif ($done -and -not (IsNew $f)) { Must 'becomes' $false "it did not go on, and nothing shows that this is the known fault P3`n$(Tale $f)"; return $false }
  Log "SEEN the kills in the large store took $([int]$clock.Elapsed.TotalMinutes) minutes: $(($steps + 'before', 'over' | ForEach-Object { "$_ $([int]$reached[$_])" }) -join ', ')"
  return $done
}

# The update as it is for its owner. Every start on trial is given 15 minutes by the installed version, and the second goes on from the copy.
# Says whether it was done.
function LargeUpdate($f, $sum, $size, $top, $speed) {
  $db = $f.db; [void](Enough $f $top $sum 1); $first = Room $top; $least = $first; Choose $f; $marks = @{}; $began = @{}; $trials = 0; $seconds = 0; $on = $false; $most = Cap 2400; $each = 900; if (-not $win -and $env:FAKE_PROVING) { $each = [int]$env:FAKE_PROVING }; $near = [Math]::Floor($each * 0.978); $wait = if ($size -gt 1GB) { 200 } else { 10 }
  $p = Launch $f.exe @('--store', $db, 'list'); [void]$p.x.Handle; $clock = [Diagnostics.Stopwatch]::StartNew()
  while (-not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) {
    $s = [int]$clock.Elapsed.TotalSeconds; $free = Room $top; if ($free -lt $least) { $least = $free }
    foreach ($e in '.original.new', '.original.sum', '.next', '.next-wal', '.before', '.kept') { if ($null -eq $marks[$e] -and (There "$db$e")) { $marks[$e] = $s; Log "   $e is there after $s s, with $free bytes free" } }
    $is = There "$db.original.new"; if ($is -and -not $on) { $seconds++ }; $on = $is
    if ((State $f) -match ' trial (\d+)' -and [int]$Matches[1] -gt $trials) { $trials = [int]$Matches[1]; $began[$trials] = $s; Log "   start $trials on trial after $s s" }
    Start-Sleep -Milliseconds $wait
  }
  $s = [int]$clock.Elapsed.TotalSeconds; $done = $p.x.HasExited; $said = ''; if ($done) { $r = Finish $p 5 'the update of the large store'; $said = $r.said; if (-not (IsNew $f)) { Log "   $($f.name): mail list -> $($r.code):`n$said" } } else { EndAll $p.x }
  Granted $f $said
  if ($env:GUEST_FAILS -eq $script:case -and -not $win) { Must 'copies' $false 'this is only for the rehearsal' }
  $one = if ($trials -ge 2) { $began[2] - $began[1] } elseif ($trials -eq 1) { $s - $began[1] } else { 0 }
  $used = $first - $least; $may = [int64](2 * $size + $size / 5 + $SPARE)
  Log "SEEN $speed MB/s: $s s and $trials starts on trial until the mail was listed. The first start took $one s, and each may take $each s. The most room in use besides the store was $used bytes, and it asks for $may`n$(Files $f)"
  Must 'room' ($used -le $may) "$used bytes were used, and it asked for $may"
  if (-not $done) { Unsure 'time' "it was not done after $s s"; return $false }
  # How much is done in 15 minutes is up to the machine, so what is right is told from what was seen.
  if (-not (IsNew $f) -and $trials -ge 2 -and $one -ge $near -and $s - $began[2] -ge $near) { Unsure 'time' "both starts used all of their time, so 15 minutes are too little on this disk`n$(Tale $f)"; return $false }
  elseif ($trials -eq 1) { Must 'time' ($one -le $each + 30) "$one s"; if ($speed -lt 100) { Unsure 'second-start' 'one start was enough here, also on the slower disk, so nobody has seen that a second one goes on from the first' } }
  elseif ($trials -eq 2 -and $one -ge $near) {
    $kept = $null -ne $marks['.original.sum'] -and $marks['.original.sum'] -lt $began[2]
    if ($kept) { Must 'time' ($seconds -eq 1) "the second copy was made $seconds times, and once is enough"; Must 'second-start' ((IsNew $f) -and $seconds -eq 1) (Tale $f) } else { Unsure 'time' 'the second copy was not done when the time was over, so there was nothing to go on from' }
  } else { Must 'time' $false "$trials starts, and the first took only $one s" }
  # Both copies are read here. What is not used after this goes, so that the next case begins with an empty disk.
  $o = @(Originals $f); $two = $o.Count -eq 1 -and $o[0].EndsWith($sum.Substring(0, 16))
  Must 'copies' ($two -and (Hash "$db.kept") -eq $sum -and (Hash $o[0]) -eq $sum) (Files $f)
  if ($two) { RemoveCopy $f $sum "${NEW} made it in try 1, and the update was done" $true }
  return $true
}
