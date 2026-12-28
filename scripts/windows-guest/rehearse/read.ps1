# Reads the scripts for Windows with PowerShell 7, and finds what the PowerShell 5.1 of Windows does not know: read.ps1 FOLDER
# It also tries how names are counted, with answers that are known.
param([string]$folder)
$bad = 0
$new = 'QuestionMark', 'QuestionQuestion', 'QuestionQuestionEquals', 'QuestionDot', 'QuestionLBracket', 'AndAnd', 'OrOr'
$made = @{}; $all = @()
foreach ($f in Get-ChildItem (Join-Path $folder '*.ps1')) {
  $e = $null; $t = $null; $tree = [Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$t, [ref]$e)
  foreach ($x in $e) { "$($f.Name):$($x.Extent.StartLineNumber) $($x.Message)"; $bad++ }
  foreach ($x in $t) { if ($new -contains "$($x.Kind)") { "$($f.Name):$($x.Extent.StartLineNumber) $($x.Text) is not in 5.1"; $bad++ } }
  # Windows reads a script without a mark at its beginning in another alphabet.
  if (@([IO.File]::ReadAllBytes($f.FullName) | Where-Object { $_ -gt 126 }).Count) { "$($f.Name) has other letters than those of ASCII"; $bad++ }
  foreach ($x in $tree.FindAll({ param($y) $y -is [Management.Automation.Language.FunctionDefinitionAst] }, $true)) { $made[$x.Name] = $true }
  $all += @{ name = $f.Name; tree = $tree }
}
# A name that nobody has made is only found in Windows when the script comes to it, and then hours are gone.
$windows = 'Get-Acl', 'icacls', 'powercfg', 'reg', 'bcdedit', 'cmd.exe', 'shutdown', 'Get-Disk', 'Set-Disk', 'Get-Volume', 'Get-Partition', 'Add-PartitionAccessPath', 'Get-NetAdapter', 'Get-CimInstance', 'Stop-Computer',
  'New-ScheduledTaskAction', 'New-ScheduledTaskPrincipal', 'New-ScheduledTaskSettingsSet', 'New-ScheduledTaskTrigger', 'Register-ScheduledTask', 'Get-ScheduledTask'
foreach ($a in $all) {
  foreach ($x in $a.tree.FindAll({ param($y) $y -is [Management.Automation.Language.CommandAst] }, $true)) {
    $name = $x.GetCommandName(); if (-not $name -or $name -match '[$\\]' -or $made[$name] -or $windows -contains $name) { continue }
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { "$($a.name):$($x.Extent.StartLineNumber) nobody has made $name"; $bad++ }
  }
}
# A function shows its names to those that it calls, and a name is the same with large and small letters. So one that hides a name of common.ps1
# changes what the others do: a `$log` of its own sends all lines to another file. Names that PowerShell has itself are not for us either.
$inside = { param($y) $z = $y.Parent; while ($z) { if ($z -is [Management.Automation.Language.FunctionDefinitionAst]) { return $true }; $z = $z.Parent }; $false }
$ours = @{}; foreach ($n in 'src', 'w', 'args', 'error', 'event', 'home', 'host', 'input', 'matches', 'pid', 'profile', 'pwd', 'sender', 'this') { $ours[$n] = $true }
foreach ($a in $all | Where-Object { $_.name -in 'common.ps1', 'odd.ps1' }) {
  foreach ($x in $a.tree.FindAll({ param($y) $y -is [Management.Automation.Language.AssignmentStatementAst] -and $y.Left -is [Management.Automation.Language.VariableExpressionAst] }, $true)) {
    if (-not (& $inside $x)) { $ours[$x.Left.VariablePath.UserPath] = $true }
  }
}
foreach ($n in 'log', 'old', 'steps', 'asks', 'FORMAT') { if (-not $ours[$n]) { "$n was not found among the names that all of them use"; $bad++ } }
foreach ($a in $all) {
  foreach ($x in $a.tree.FindAll({ param($y) $y -is [Management.Automation.Language.AssignmentStatementAst] -or $y -is [Management.Automation.Language.ForEachStatementAst] -or $y -is [Management.Automation.Language.ParameterAst] }, $true)) {
    $v = if ($x -is [Management.Automation.Language.AssignmentStatementAst]) { $x.Left } elseif ($x -is [Management.Automation.Language.ForEachStatementAst]) { $x.Variable } else { $x.Name }
    if ($v -isnot [Management.Automation.Language.VariableExpressionAst] -or -not (& $inside $x)) { continue }
    if ($ours[$v.VariablePath.UserPath]) { "$($a.name):$($x.Extent.StartLineNumber) hides the name $($v.VariablePath.UserPath)"; $bad++ }
  }
}
# Every case has a function, and each of its points is looked at somewhere.
$text = ($all | ForEach-Object { $_.tree.Extent.Text }) -join "`n"
foreach ($line in Get-Content (Join-Path $folder 'cases.txt') | Where-Object { $_ -match '^[ABC]\s' -and $_ -notmatch '\slook$' }) {
  $p = $line.Trim() -split '\s+'; $case = ($p[1] -split '-')[0]; if (-not $made["Case-$case"]) { "nobody has made Case-$case"; $bad++ }
  foreach ($point in $p[4..($p.Count - 1)]) {
    # Only this one may be missing. See cases.txt.
    if ($point.EndsWith('?')) { $point = $point.TrimEnd('?'); if ($point -ne 'step-emptied') { "$($p[1]) lets $point be missing"; $bad++ } }
    # And only these two may be refused by Windows.
    if ($point.EndsWith('~')) { $point = $point.TrimEnd('~'); if ($p[1] -ne 'link' -or $point -notin 'file-refused', 'unchanged') { "$($p[1]) lets $point be refused"; $bad++ } }
    # Some are put together, as step-X and fails-X, and two come from the host.
    if ($point -in 'counted', 'landed' -or $text.Contains("'$point'")) { continue }
    if ($point -match '^step-(\w+)$' -and $text.Contains("'$($Matches[1])'")) { continue }
    if ($point -match '^enough-(\w+)$' -and $text.Contains("side = '$($Matches[1])'")) { continue }
    if ($point -match '^(fails|killed)-(.+)$' -and $text.Contains("`"`$how-$($Matches[2])`"")) { continue }
    "$($p[1]) wants $point, and no script says it"; $bad++
  }
}
# The count, also with a draft that is there twice and one that lost its text.
function Say($f, $list) { return @{ code = 0; said = $script:answer } }
foreach ($n in 'Subjects', 'Sorted') { Invoke-Expression ($all | Where-Object { $_.name -eq 'common.ps1' }).tree.Find({ param($x) $x -is [Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq $n }.GetNewClosure(), $true).Extent.Text }
function Expect($field, $answer, $right) { $script:answer = $answer; $is = Subjects 'x' $field $field; if ($is -cne $right) { "$field says '$is' and not '$right'"; $script:bad++ } }
$old = '{"draft":1,"from_message":{"to":"bo@example.test","subject":"olddraft","body":"Before"}}'
Expect 'threads' '{"threads":[{"count":1,"from_message":{"subject":"second"}},{"count":1,"from_message":{"subject":"first"}}]}' 'first,second'
Expect 'threads' '{"threads":[{"count":2,"from_message":{"subject":"first"}}]}' 'first*2'
Expect 'drafts' "{`"drafts`":[$old]}" 'olddraft=Before'
Expect 'drafts' "{`"drafts`":[$old,$old]}" 'olddraft=Before,olddraft=Before'
Expect 'drafts' "{`"drafts`":[$($old.Replace('Before', ''))]}" 'olddraft='
Expect 'drafts' '{"drafts":[]}' ''
Expect 'scheduled' '{"scheduled":[{"leaves":1800950400,"to":"bo@example.test","subject":"queued"}]}' 'queued=1800950400'
Expect 'scheduled' '{"scheduled":[{"leaves":1,"to":"eve@example.test","subject":"queued"}]}' 'queued=1 to eve@example.test'
if ($bad) { "$bad things are wrong"; exit 1 }
'the scripts can be read'
