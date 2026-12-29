# The cases where the update is ended before it is done. Read by guest.ps1 after common.ps1.

# Whether nothing is lost in this moment, looked at from outside. The store has to be as it was, or a whole copy of it has to be there.
# $known is what Undisturbed found for the store with the name $store.
function Safe($f, $store, $known) {
  $db = $f.db; if (-not (There $db)) { return $false }
  # Not $log: PowerShell shows the names of a function to those that it calls, and Log writes in the file with that name.
  $is = Hash $db; $tail = if ((Size "$db-wal") -gt 0) { Hash "$db-wal" } else { 'none' }
  if ($is -eq $known.sum -and $tail -eq 'none') { return $true }
  $wal = J $src "$store.wal"; $was = if (There $wal) { Hash $wal } else { 'none' }
  if ($is -eq (Hash (J $src "$store.db")) -and $tail -eq $was) { return $true }
  # Ended while the log went into the store. The log is whole, and is used again by whoever opens the store.
  if ($was -ne 'none' -and $tail -eq $was -and (FormatOf $db) -eq $f.old.f -and (OldNames $f $db) -ceq (Expected $store)) { return $true }
  return [bool](WholeCopy $f $known.sum)
}
# Starts the update until the installed version has given it up, or it went well.
function UntilOver($f) {
  $told = ''; for ($n = 0; $n -lt 4 -and (State $f) -match ' trial | restore '; $n++) { $told += (Say $f @('update', 'try') 300).said }
  return $told
}
# What must hold at once after each end. Gives the step.
function AtOnce($f, $store, $known, $label) {
  $db = $f.db; $at = Step $f; $form = FormatOf $db; Log "   ended ($label) at the step ${at}:`n$(Tale $f)"
  Must 'store-there' (There $db) "$at`n$(Tale $f)"; if (-not (There $db)) { return $at }
  Must 'never-half' ($form -eq $f.old.f -or $form -eq $FORMAT) "$at, the format is $form`n$(Tale $f)"
  Must 'same-or-copied' (Safe $f $store $known) "$at`n$(Tale $f)"
  if ($form -eq $FORMAT) {
    $copy = WholeCopy $f $known.sum; Must 'changed-is-noted' ($at -eq 'over' -or (State $f) -match ' copy ') "$at`n$(Tale $f)"
    if ($copy) { Must 'old-names' ((OldNames $f $copy) -ceq (Expected $store)) "$at, the copy has:`n$(OldNames $f $copy)" }
  } else { $is = OldNames $f $db; Must 'old-names' ($is -ceq (Expected $store)) "$at, the store has:`n$is" }
  Keep $f "ended-$at" $store; return $at
}
# The same, and that one more start is enough.
function AfterEnd($f, $store, $known, $label) {
  $at = AtOnce $f $store $known $label; $db = $f.db; if (-not (There $db)) { return $at }
  $r = Say $f @('list') 300; $is = Names $f; Must 'goes-on' ($r.code -eq 0 -and $is -ceq (Expected $store)) "after $at it has:`n$is`nand not:`n$(Expected $store)`n$($r.said)"
  $left = @('.next', '.next-wal', '.before', '.before.new', '.original.new', '.original.sum') | Where-Object { There "$db$_" }
  Must 'settled' ((IsNew $f) -and (FormatOf $db) -eq $FORMAT -and -not $left) "after ${at}:`n$(Tale $f)"
  Must 'kept-is-store' ((Hash "$db.kept") -eq $known.sum -and [bool](@(Originals $f) | Where-Object { (Hash $_) -eq $known.sum })) "after ${at}:`n$(Files $f)"
  Keep $f "after-$at" $store
  return $at
}

function Case-kill($v) {
  $f = Place "kill-$v" $v; Install $f; Put $f; $known = @{}; $reached = @{}
  foreach ($s in "$v-kill", "$v-kill-log") { $known[$s] = Undisturbed $f $s; if (-not $known[$s]) { return } }
  $count = 0; $random = New-Object Random (100 + $f.old.f); $all = [Diagnostics.Stopwatch]::StartNew()
  # Only an update that was ended has reached a step. One that ended by itself is looked at too.
  function Ended($store, $label, $hit) {
    $at = AfterEnd $f $store $known[$store] $label; if ($hit -or $at -eq 'over') { $reached[$at] = 1 + [int]$reached[$at] } else { Log "   it was not ended in the update, so $at does not count" }
    return $at
  }
  # Only one that ended an update at one of its steps counts. When it was over already, or nothing of it could be seen yet, what is left is looked at too, and
  # another is tried.
  for ($n = 1; $n -le 60 -and $count -lt 20 -and $all.Elapsed.TotalMinutes -lt 9; $n++) {
    $store = if ($n % 2) { "$v-kill" } else { "$v-kill-log" }; $ms = [int]($random.NextDouble() * 1.1 * $known[$store].ms)
    Fill $f $store; Choose $f; $hit = KillAfter $f $ms; $at = Ended $store "number $n, after $ms ms" $hit
    if ($hit -and $at -ne 'before') { $count++; Must 'kills' $true }
  }
  if ($count -lt 20) { Unsure 'kills' "only $count of $($n - 1) ended an update at a step, and it has to be 20" }
  Log "SEEN ended by chance with ${v}: $count at a step, and $([int]$reached['before']) more before the first step, which do not count"
  # Then each step that chance did not reach. First only by being quick, and later with another program that holds a file for a moment there.
  foreach ($step in $steps) {
    $clock = [Diagnostics.Stopwatch]::StartNew(); $most = (Cap 180)
    for ($n = 0; $n -lt 40 -and -not $reached[$step] -and $clock.Elapsed.TotalSeconds -lt $most -and $all.Elapsed.TotalMinutes -lt 17; $n++) {
      $store = if ($step -eq 'emptied' -or $n % 2) { "$v-kill-log" } else { "$v-kill" }
      $holder = if ($n -ge 4) { Holder $f $step } else { $null }
      Fill $f $store; Choose $f; $hit = KillAt $f (Sign $step) 120 0 $holder
      # What we hold ourselves can make a whole start fail, and then one more start is not enough, as it has to be after an end. The mail has to be
      # there all the same, and it is tried again. It does not count as a step, so a step that is only reached in this way is not decided.
      if ($holder -and (State $f) -match " trial 2 |bad ${NEWR}") {
        Log "   a start failed while $($holder.file) was held, wanted $step, so this does not count"; [void](AtOnce $f $store $known[$store] "wanted $step, held"); continue
      }
      [void](Ended $store "wanted $step, try $($n + 1)" $hit)
    }
    # The log can be emptied too fast to be hit. Only for that step this is no fault by itself: verdict.py says what else has to be shown then.
    if ($reached[$step]) { Must "step-$step" $true } elseif ($step -eq 'emptied') { NotCovered "step-$step" "it was never ended there in $n tries" }
    else { Unsure "step-$step" "it was never ended there in $n tries" }
  }
  Log "SEEN ended with ${v}: $(($steps + 'before', 'over' | ForEach-Object { "$_ $([int]$reached[$_])" }) -join ', ')"
}

# Only the new version ends, and the installed one lives: it has to begin the new one again by itself, with what was asked for.
function Case-alone($v) {
  $f = Place "alone-$v" $v; Install $f; Put $f; $store = "$v-kill"; $known = Undisturbed $f $store; if (-not $known) { return }
  foreach ($step in 'second', 'copying') {
    $hit = $false; $sign = Sign $step
    for ($n = 0; $n -lt 10 -and -not $hit; $n++) {
      Fill $f $store; Choose $f; $p = Launch $f.exe @('--store', $f.db, 'list'); [void]$p.x.Handle; $inner = $null; $clock = [Diagnostics.Stopwatch]::StartNew(); $most = Cap 60
      while (-not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) {
        if (-not $inner) { $inner = Inner $p.x }
        if ($inner -and (& $sign)) { break }; [Threading.Thread]::SpinWait(5000)
      }
      $struck = $false; if ($inner -and (& $sign) -and (State $f) -match ' trial 1 ') { try { $inner.Kill(); $struck = $true } catch { } }
      # The installed one writes down a second start only when the first has failed. So that is what shows that it was ended in time.
      while ($struck -and -not $hit -and -not $p.x.HasExited -and $clock.Elapsed.TotalSeconds -lt $most) { $hit = (State $f) -match ' trial 2 '; if (-not $hit) { [Threading.Thread]::Sleep(20) } }
      $r = Finish $p 120 'mail list'
    }
    if (-not $hit) { Unsure 'ended-alone' "the new version was never ended by itself at the step $step, in $n tries"; continue }
    Must 'ended-alone' $true; Log "   the new version was ended at ${step}, and mail list -> $($r.code):`n$($r.said)`n$(Tale $f)"
    Must 'starts-again' ($r.code -eq 0 -and $r.said -match 'killed4' -and (IsNew $f) -and (FormatOf $f.db) -eq $FORMAT -and (Hash "$($f.db).kept") -eq $known.sum) "it ended with $($r.code)`n$($r.said)`n$(Tale $f)"
    Has $f (Expected $store); Keep $f "alone-$step" $store
  }
}

# Two starts in a row that fail after the swap, by themselves and by being ended. The installed program puts the store from before back.
function Case-twice($v) {
  $f = Place "twice-$v" $v; Install $f; Put $f; $known = Undisturbed $f $v; if (-not $known) { return }
  foreach ($how in 'fails', 'killed') {
    if ($how -eq 'fails') { Fill $f $v; Choose $f; Block $f }
    else {
      # The first start can be over before it is ended, and then the second is not ended either. So it is tried again from the beginning.
      $met = $false
      for ($n = 0; $n -lt 10 -and -not $met; $n++) {
        Fill $f $v; Choose $f; Block $f
        if ((KillAt $f (Sign 'swapped') 120) -and (State $f) -match ' trial 1 ') { $met = KillAt $f { (Peek $f.state) -match '(?m)^trial 2 ' -and (Inner $p.x) } 120 }
      }
      if (-not $met) { Unsure "$how-given-up" "it was not ended in both starts in $n tries`n$(Tale $f)" }
    }
    [void](UntilOver $f); $s = State $f
    # Nothing has asked the old version for mail yet, so the bytes are those of the copy.
    Must "$how-back-bytes" ((Hash $f.db) -eq $known.sum -and (Size "$($f.db)-wal") -le 0) (Tale $f)
    Must "$how-given-up" ($s -match "bad ${NEWR}" -and (Version $f) -eq $f.old.n) $s
    Must "$how-extra-copy" ([bool](@(Originals $f) | Where-Object { (Hash $_) -eq $known.sum })) (Files $f)
    Has $f (Expected $v) "$how-names"; Keep $f "$how-back" $v
    Unblock $f; Choose $f; [void](Say $f @('list') 300); Must 'forward' (IsNew $f) (Tale $f); Has $f (Expected $v) 'forward'; Keep $f "$how-forward" $v
  }
}

# The machine is cut off by the host as soon as it is told that a step is reached. What is left is looked at in the next start.
# Of the ten, 6 are meant for before the swap and 4 for after it. Case-cuts sees where they really were.
function Case-cut($number, $v) {
  $signs = 'changed', 'swapped', 'named', 'noted', 'swapped'; $step = $signs[([int]$number - 1) % $signs.Count]
  # The mark is a file beside the folder of the case, so it cannot have the name of that.
  $f = Place "cut-$number" $v; $mark = J $w "mark-cut-$number"
  if (-not (Test-Path $mark)) {
    Install $f; Put $f
    for ($n = 1; $n -le 4; $n++) {
      Fill $f $v; Choose $f; foreach ($x in Get-ChildItem $f.dir -Recurse -File -Force) { Firm $x.FullName }
      # Windows writes the names of files a few seconds later. What is lost of the time before the update says nothing about the program.
      Mark $mark $step; Start-Sleep (Cap 6)
      # Another program holds a file from the first try on, so that the update waits there until the machine is off. Windows writes the names of
      # files a moment after they are changed, so the swap gets that moment.
      [void](KillAt $f (Sign $step) 120 $(if ($step -eq 'swapped') { 300 } else { 0 }) (Holder $f $step) { Tell "$(Get-Date -Format HH:mm:ss) CUT $script:case $step"; Start-Sleep (Cap 30) })
      # Only a machine that was not cut off comes here.
      Log "   not cut off at $step, try ${n}:`n$(Tale $f)"
    }
    Remove-Item $mark; Unsure 'landed' "the step $step was not seen, or the host did not cut the machine off"; return
  }
  $at = Step $f; $form = FormatOf $f.db; Log "SEEN after the cut at ${step}: it is at $at`n$(Tale $f)"
  # One that was given up is neither, and nor is one that was meant for after the swap and is before it now.
  $side = if ($form -eq $FORMAT) { 'after' } elseif ($form -eq $f.old.f -and $at -ne 'over' -and $step -ne 'swapped') { 'before' } else { 'neither' }; Mark (J $w "side-$number") $side
  Must 'store-there' (There $f.db) (Tale $f); $all = Expected $v; if (-not (There $f.db)) { return }
  # The host counts it as the cut left it. It has to be the whole store from before or the whole changed one, whatever the program makes of it afterwards.
  $noted = (State $f) -match ' copy '; Keep $f 'found' $v
  # Then the installed program goes on as it does for its owner, and nothing is put right for it: no copy is put back here, and no file is moved.
  $r = Say $f @('list') 300; $is = Names $f; Keep $f 'after' $v
  # There is one state that the program does not get out of by itself, and says so: docs/adr/0011-updates.md, as it is in 0.1.6, under `After a loss of power`. The changed
  # store is there without a noted copy, and the version before refuses it. The mail is whole then, which the host has to see. That is not decided, and never a pass.
  if ($is -cne $all -and $form -eq $FORMAT -and (FormatOf $f.db) -eq $FORMAT -and -not $noted -and (State $f) -notmatch ' copy ' -and $r.code -ne 0 -and
      $r.said -match "was made by a newer version of this program \(format $FORMAT\)") {
    Unsure 'mail-whole' "the changed store is there after the cut at ${step} without a noted copy, and the version before refuses it`n$(Tale $f)"; return
  }
  Must 'mail-whole' ($is -ceq $all) "after the cut at $step it has:`n$is`nand not:`n$all`n$(Tale $f)"
}

# Where the ten cuts were, seen in the start after each. How many there have to be was written down before any was tried: a cut that is late is
# always after the swap, and says nothing about what is before it.
function Case-cuts {
  $sides = @(1..10 | ForEach-Object { (Peek (J $w "side-$($_.ToString('00'))")).Trim() })
  foreach ($x in @{ side = 'before'; least = 4 }, @{ side = 'after'; least = 2 }) {
    $n = @($sides | Where-Object { $_ -eq $x.side }).Count
    if ($n -ge $x.least) { Must "enough-$($x.side)" $true } else { Unsure "enough-$($x.side)" "$n cuts were $($x.side) the swap, and it has to be $($x.least). They were: $($sides -join ' ')" }
  }
  Log "SEEN the ten cuts were, compared to the swap: $($sides -join ' ')"
}
