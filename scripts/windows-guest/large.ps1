# A store of 7.36 GB, on a disk that is as slow as the host makes it. Read by guest.ps1 after common.ps1 and kill.ps1.
# To read all of it takes minutes on a slow disk, so its sum comes from the host, and nothing is read more often than it has to be.

# The host looks at this store where it is, in the next pause. Nothing here may change it before that.
function KeepThere($f, $label) {
  $line = "$script:case`t$label`t@SLOW:data/mail.db`t-`tbig`tsame`n"
  $s = New-Object IO.FileStream (J (Drive 'OUT') 'list.txt'), ([IO.FileMode]::Append); try { $b = $utf.GetBytes($line); $s.Write($b, 0, $b.Length); $s.Flush($true) } finally { $s.Close() }
}
function Load($f) {
  Install $f; Put $f; Get-ChildItem $f.data -Force | Remove-Item -Recurse -Force -ErrorAction Stop
  $clock = [Diagnostics.Stopwatch]::StartNew(); CopyFirm (J (Drive 'BIG') 'big.db') $f.db; Log "   $(Size $f.db) bytes were written in $([int]$clock.Elapsed.TotalSeconds) s"
}
# The drafts and what waits, exactly. The list shows only the latest of the messages, and count.py counts all of them.
function Few($f) { "$(Subjects $f 'drafts' 'drafts') | $(Subjects $f 'scheduled' 'scheduled')" }

function Case-large($part) {
  $top = Drive 'SLOW'; $f = Place 'large' 'v013' (J $top 'data'); $db = $f.db; $sum = (Text (J $src 'big.sum')).Trim(); $few = "olddraft=Before | queued=$((Text (J $src 'leaves.txt')).Trim())"
  Load $f; $size = Size $db; Log "=== a store of $size bytes, with $(Room $top) bytes free beside it"
  if ($part -eq 'kill') { LargeKills $f $sum } else { LargeUpdate $f $sum $size $top ([int]$part) }
  Must 'becomes' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT) (Tale $f); $is = Few $f; Must 'becomes' ($is -ceq $few) "it has: $is, and not: $few"
  # Nothing uses it any more, and its log is a part of it.
  EndAll; KeepThere $f 'after'
}

# Ended at each step. The second copy stays from one time to the next, as it does for somebody whose computer is turned off, so only the
# first round makes it.
function LargeKills($f, $sum) {
  # One of 7 GB is ended about a second and a half later for each try, and a small one of the rehearsal at once.
  $db = $f.db; $reached = @{}; $part = [int]((Size $db) / 5MB)
  foreach ($step in ($steps | Where-Object { $_ -ne 'emptied' })) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    for ($n = 0; $n -lt 8 -and -not $reached[$step] -and $clock.Elapsed.TotalMinutes -lt 13; $n++) {
      # The store from before gets its name back, without another copy of 7 GB.
      if ((FormatOf $db) -eq $FORMAT) { if ((Size "$db.before") -le 0) { Load $f } else { Remove-Item $db; [IO.File]::Move("$db.before", $db) } }
      foreach ($e in '.before', '.next', '.next-wal', '.next-shm', '-wal', '-shm') { if (There "$db$e") { Remove-Item "$db$e" -Force } }
      # In the middle of a copy and of the change, and not at their beginning.
      $late = switch ($step) { 'second' { $part * ($n + 1) } 'copying' { $part * ($n + 1) } 'changing' { $part * $n / 4 } default { 0 } }
      if ($step -eq 'second') { foreach ($o in @(Originals $f) + "$db.original.sum" + "$db.original.new") { if (There $o) { Remove-Item $o -Force } } }
      Choose $f; [void](KillAt $f (Sign $step) 600 $late $(if ($n -ge 2) { Holder $f $step })); $at = Step $f; $reached[$at] = 1 + [int]$reached[$at]; $form = FormatOf $db
      Log "   wanted $step, ended at ${at}: $(Tale $f)"
      Must 'store-there' (There $db) (Tale $f); if (-not (There $db)) { throw 'the store is gone, so nothing more can be tried with it' }
      $whole = if ($form -eq $f.old.f) { (Hash $db) -eq $sum -and (Size "$db-wal") -le 0 } else { [bool](WholeCopy $f $sum) }
      Must 'same-or-copied' $whole "$at $(Tale $f)"
      # It went all the way, so the next one needs the store again.
      if ($at -eq 'over') { Load $f }
    }
    if ($reached[$step]) { Must "step-$step" $true } else { Unsure "step-$step" "it was never ended there in $n tries" }
  }
  if ((State $f) -match ' trial ') { [void](Say $f @('list') 1800) } else { Choose $f; [void](Say $f @('list') 1800) }
}

# The update as it is for its owner. Every start on trial is given 15 minutes by the installed version, and the second goes on from the copy.
function LargeUpdate($f, $sum, $size, $top, $speed) {
  $db = $f.db; $first = Room $top; $least = $first; Choose $f; $marks = @{}; $began = @{}; $trials = 0; $seconds = 0; $on = $false; $most = Cap 3300; $wait = if ($size -gt 1GB) { 200 } else { 10 }
  $p = Launch $f.exe @('--store', $db, 'list'); [void]$p.x.Handle; $clock = [Diagnostics.Stopwatch]::StartNew()
  while (-not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) {
    $s = [int]$clock.Elapsed.TotalSeconds; $free = Room $top; if ($free -lt $least) { $least = $free }
    foreach ($e in '.original.new', '.original.sum', '.next', '.next-wal', '.before', '.kept') { if ($null -eq $marks[$e] -and (There "$db$e")) { $marks[$e] = $s; Log "   $e is there after $s s, with $free bytes free" } }
    $is = There "$db.original.new"; if ($is -and -not $on) { $seconds++ }; $on = $is
    if ((State $f) -match ' trial (\d+)' -and [int]$Matches[1] -gt $trials) { $trials = [int]$Matches[1]; $began[$trials] = $s; Log "   start $trials on trial after $s s" }
    Start-Sleep -Milliseconds $wait
  }
  $s = [int]$clock.Elapsed.TotalSeconds; $done = $p.x.HasExited; $r = Finish $p 5 'the update of the large store'
  $one = if ($trials -ge 2) { $began[2] - $began[1] } elseif ($trials -eq 1) { $s - $began[1] } else { 0 }
  $used = $first - $least; $may = [int64](2 * $size + $size / 5 + $SPARE)
  Log "SEEN $speed MB/s: $s s and $trials starts on trial until the mail was listed. The first start took $one s, and each may take 900 s. The most room in use besides the store was $used bytes, and it asks for $may. $(Files $f)"
  Must 'room' ($used -le $may) "$used bytes were used, and it asked for $may"
  if (-not $done) { return }
  # How much is done in 15 minutes is up to the machine, so what is right is told from what was seen.
  if (-not (IsNew $f) -and $trials -ge 2 -and $one -ge 880 -and $s - $began[2] -ge 880) { Unsure 'time' "both starts used all of their time, so 15 minutes are too little on this disk. $(Tale $f)" }
  elseif ($trials -eq 1) { Must 'time' ($one -le 930) "$one s"; if ($speed -lt 100) { NotCovered 'second-start' 'one start was enough here, also on the slower disk' } }
  elseif ($trials -eq 2 -and $one -ge 880) {
    $kept = $null -ne $marks['.original.sum'] -and $marks['.original.sum'] -lt $began[2]
    if ($kept) { Must 'time' ($seconds -eq 1) "the second copy was made $seconds times, and once is enough" } else { Unsure 'time' 'the second copy was not done when the time was over, so there was nothing to go on from' }
  } else { Must 'time' $false "$trials starts, and the first took only $one s" }
  $o = @(Originals $f); $two = $o.Count -eq 1 -and $o[0].EndsWith($sum.Substring(0, 16))
  Must 'copies' ($two -and (Hash "$db.kept") -eq $sum -and (Hash $o[0]) -eq $sum) (Files $f)
}
