# Gives the lines of words.txt to common.ps1, and sees what comes to the file, the port and the screen: words.ps1 FOLDER EMPTY
param([string]$folder, [string]$empty)
$src = $empty; $w = $empty; $script:case = 'letters'; $env:GUEST_SERIAL = [IO.Path]::Combine($empty, 'serial.txt'); $env:GUEST_DEAF = '0'
. ([IO.Path]::Combine($folder, 'common.ps1'))
$bad = 0; $mark = 'https://files.example.test/draft?sig=MARKED-LINK&token=MARKED-SECRET'; $given = ''; $n = 0
foreach ($l in [IO.File]::ReadAllLines([IO.Path]::Combine($folder, 'rehearse', 'words.txt'))) {
  if ($l.StartsWith('> ')) { $given = $l.Substring(2).Replace('\n', "`n").Replace('%', "$empty/").Replace('~', $mark); continue }
  if (-not $l.StartsWith('< ')) { continue }
  $script:only = $false; $n++; $is = Public $given; $right = '\A' + [regex]::Escape($l.Substring(2)).Replace('\#', '[0-9]+') + '\z'
  if ($is -cnotmatch $right -or $is -match 'MARKED') { "line $n comes out as '$is'"; $bad++ }
  Log $given
}
# A fault whose words nobody knows: where it was is shown, and nothing else of it.
try { [void][IO.File]::ReadAllText([IO.Path]::Combine($empty, $mark)) } catch { $is = Public "BROKEN letters $(Fault $_)" }
if ($is -cnotmatch '\ABROKEN letters an answer that is not on the list, [0-9]+ characters // it is a (Directory|File)NotFoundException with the number 0x[0-9A-F]{8}( // an answer that is not on the list, [0-9]+ characters)?\z') { "a fault comes out as '$is'"; $bad++ }
foreach ($f in $env:GUEST_SERIAL, $log) {
  $t = Peek $f; if ($t -match 'MARKED' -or @($t -split "`n" | Where-Object { $_ }).Count -ne $n) { "not all of it came to $f, or something that is marked"; $bad++ }
}
if ($n -lt 40) { "only $n lines were tried"; $bad++ }
if ($bad) { "$bad things are wrong"; exit 1 }
'nothing but what is on the list leaves the guest'
