# Tries what the trial says about where an update is, with files that are put there by hand: places.ps1 FOLDER EMPTY
# A kill lands where chance puts it, so a fault in this could hide in a rehearsal that is green. Here each moment is there for as long as it takes.
# It also tries that a line for the host is not lost when the port does not work for a moment.
param([string]$folder, [string]$empty)
$src = $empty; $w = $empty; $script:case = 'places'; $env:GUEST_SERIAL = [IO.Path]::Combine($empty, 'serial.txt'); $env:GUEST_DEAF = '0'
foreach ($x in 'common', 'kill') { . ([IO.Path]::Combine($folder, "$x.ps1")) }
$bad = 0
$f = Place 'moment' 'v013'; $f.log = $true
foreach ($d in $f.data, $f.versions) { [void](New-Item -ItemType Directory $d -Force) }

# The first page of a store with this format.
function Page($format) { $b = New-Object byte[] 100; [void][Text.Encoding]::ASCII.GetBytes('SQLite format 3', 0, 15, $b, 0); $b[63] = $format; return , $b }
# $files: the ending of a file, and what is in it: the format of a store, or `empty`, or `some`. $state: trial, copy or over.
function Moment($what, $files, $state, $step, $signs) {
  Get-ChildItem $f.data -Force | Remove-Item -Force
  foreach ($e in $files.Keys) {
    $b = switch ($files[$e]) { 'empty' { , (New-Object byte[] 0) } 'some' { , (New-Object byte[] 40) } default { , (Page $files[$e]) } }
    [IO.File]::WriteAllBytes("$($f.db)$e", $b)
  }
  Choose $f
  if ($state -eq 'copy') { Write-Text $f.state ((Text $f.state) -replace 'end\n', "copy $($f.db)`nend`n") }
  if ($state -eq 'over') { Write-Text $f.state ((Text $f.state) -replace 'trial .*\n', '') }
  $is = Step $f; if ($is -ne $step) { "$what is the step $is, and not $step"; $script:bad++ }
  $seen = @('changing', 'changed', 'named', 'noted', 'swapped' | Where-Object { & (Sign $_) }) -join ' '
  if ($seen -ne $signs) { "$what has the signs '$seen', and not '$signs'"; $script:bad++ }
}
$o = '.original-0123456789abcdef'
Moment 'a store with a log' @{ '' = 17; '-wal' = 'some' } 'trial' 'before' ''
Moment 'a log that was emptied' @{ '' = 17; '-wal' = 'empty'; '.before.new' = 17 } 'trial' 'emptied' ''
Moment 'the second copy' @{ '' = 17; '.before.new' = 17; '.original.new' = 'some' } 'trial' 'second' ''
Moment 'the copy that is changed' @{ '' = 17; '.before.new' = 17; $o = 17; '.next' = 'some' } 'trial' 'copying' ''
Moment 'a log that has nothing in it yet' @{ '' = 17; $o = 17; '.next' = 17; '.next-wal' = 'empty'; '.next-shm' = 'empty' } 'trial' 'copying' ''
Moment 'the change in the log' @{ '' = 17; $o = 17; '.next' = 17; '.next-wal' = 'some' } 'trial' 'changing' 'changing'
Moment 'the change in the store and still in the log' @{ '' = 17; $o = 17; '.next' = 18; '.next-wal' = 'some' } 'trial' 'changing' 'changing'
Moment 'a change with an empty log' @{ '' = 17; $o = 17; '.next' = 18; '.next-wal' = 'empty' } 'trial' 'changed' 'changed'
Moment 'a change without a log' @{ '' = 17; $o = 17; '.next' = 18 } 'trial' 'changed' 'changed'
Moment 'the other name' @{ '' = 17; $o = 17; '.next' = 18; '.before' = 17 } 'trial' 'named' 'changed named'
Moment 'the note' @{ '' = 17; $o = 17; '.next' = 18; '.before' = 17 } 'copy' 'noted' 'changed named noted'
Moment 'the swap' @{ '' = 18; $o = 17; '.before' = 17 } 'copy' 'swapped' 'named noted swapped'
Moment 'the copy with its last name, and still on trial' @{ '' = 18; $o = 17; '.kept' = 17; '.kept.from' = 'some' } 'copy' 'swapped' 'swapped'
Moment 'the end' @{ '' = 18; $o = 17; '.kept' = 17; '.kept.from' = 'some' } 'over' 'over' ''
Moment 'an update that was given up' @{ '' = 17; $o = 17 } 'over' 'over' ''

# What the host hears when the port does not work so many times in a row for the first line, and then does for the second.
function Heard($deaf, $right) {
  if (Test-Path $env:GUEST_SERIAL) { Remove-Item $env:GUEST_SERIAL }
  $env:GUEST_DEAF = "$deaf"; Tell 'one'; $env:GUEST_DEAF = '0'; Tell 'two'
  $is = ((Peek $env:GUEST_SERIAL) -split "`n" | Where-Object { $_ }) -join ' '; if ($is -ne $right) { "with $deaf faults the host hears '$is', and not '$right'"; $script:bad++ }
}
foreach ($n in 0, 1, 2, 3) { Heard $n 'one two' }

# Which lines the log of a store has to have, after what was done with it.
function Lines($what, $marks, $right) {
  $at = "store $what"; foreach ($m in $marks -split ' ') { Called $at $m }
  $is = (Calls $at $true) -replace ' since:\d+-\d+$', ''; if ($is -ne $right) { "$what has the lines '$is', and not '$right'"; $script:bad++ }
}
Lines 'one that nobody asked' '-' ''
Lines 'one that was asked' '- list +list drafts +drafts list' ' calls:list=1-2,drafts=1'
Lines 'one that was put there again' '- list +list - drafts +drafts' ' calls:drafts=1'
Lines 'one that was told to go back' '- list +list update-back +update-back' ' calls:list=1,update-back=1'
Lines 'one that went back without a copy' '- update-back' ' calls:update-back=0-1'
Lines 'a copy with lines of its own' '- list +list = list +list drafts +drafts < drafts +drafts' ' calls:list=1,drafts=1'
Lines 'a copy with nothing in it' '- = list +list < drafts +drafts' ' calls:drafts=1'
Lines 'a copy of which nobody said when' '- list +list < drafts +drafts' ' calls:drafts=1'
Lines 'a command that was refused' '- list +list list ~list' ' calls:list=1'
Lines 'only one that was refused' '- list ~list' ''
if ($bad) { "$bad things are wrong"; exit 1 }
'each step is told from the others, no line is lost, and each store has its own'
