# Runs as SYSTEM at every start, from the folder where setup.ps1 has put it. The disks for the stores get a letter, and the user may write on them.
# What is right already is left alone. With -Wait it runs as the user, and waits until that has been done in this start.
param([switch]$Wait)
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { exit 1 }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$mark = "$env:ProgramData\guest\disks.txt"

if ($Wait) {
  # What was written in an earlier start is older than this one.
  $since = [DateTime]::UtcNow.AddMilliseconds(-[Environment]::TickCount)
  $end = (Get-Date).AddMinutes(5)
  while ((Get-Date) -lt $end) {
    if ((Test-Path $mark) -and (Get-Item $mark).LastWriteTimeUtc -gt $since) { exit 0 }
    Start-Sleep 2
  }
  [IO.File]::AppendAllText("$here\disks-late.txt", "$(Get-Date -Format HH:mm:ss) nothing was said about the disks in 5 minutes, so nothing was tried in this start`r`n")
  exit 1
}

$known = 'OUT', 'SMALL', 'EXFAT', 'BIG', 'SLOW'
# Windows can need a moment to find them. Its own disk and the stick are not counted.
$end = (Get-Date).AddSeconds(90)
do {
  Start-Sleep 2
  $all = @(Get-Disk -ErrorAction SilentlyContinue)
  $ours = @($all | Where-Object { -not $_.IsBoot -and -not $_.IsSystem -and "$($_.BusType)" -ne 'USB' })
  foreach ($x in $ours) {
    if ($x.IsOffline) { Set-Disk -Number $x.Number -IsOffline $false }
    if ($x.IsReadOnly) { Set-Disk -Number $x.Number -IsReadOnly $false }
  }
  $found = @(Get-Volume -ErrorAction SilentlyContinue | Where-Object { $known -contains $_.FileSystemLabel })
} until (($all.Count -gt 0 -and $found.Count -ge $ours.Count) -or (Get-Date) -ge $end)

$out = @("disks for stores: $($ours.Count), found by name: $($found.Count)")
foreach ($label in $known) {
  $v = $found | Where-Object { $_.FileSystemLabel -eq $label } | Select-Object -First 1
  if (-not $v) { $out += "$label is not in the machine now"; continue }
  if ("$($v.DriveLetter)" -notmatch '^[A-Z]$') {
    # Not what Windows says about it, but only that it did not go.
    try { $v | Get-Partition | Add-PartitionAccessPath -AssignDriveLetter -ErrorAction Stop | Out-Null } catch { $out += "$label could not get a letter" }
    $v = Get-Volume | Where-Object { $_.FileSystemLabel -eq $label } | Select-Object -First 1
  }
  if ("$($v.DriveLetter)" -notmatch '^[A-Z]$') { $out += "$label has no letter"; continue }
  $root = "$($v.DriveLetter):\"
  # Everybody can write on a disk that knows no rights.
  if ("$($v.FileSystem)" -ne 'NTFS') { $out += "$label is $root $($v.FileSystem) $($v.Size)"; continue }
  $acl = Get-Acl $root
  $right = $acl.AreAccessRulesProtected -and @($acl.Access | Where-Object { "$($_.IdentityReference)" -like '*\test' -and "$($_.FileSystemRights)" -eq 'FullControl' }).Count -gt 0
  if (-not $right) { [void](& icacls $root /inheritance:r /grant "test:(OI)(CI)F" /grant "*S-1-5-18:(OI)(CI)F" /grant "*S-1-5-32-544:(OI)(CI)F" 2>&1) }
  $out += "$label is $root $($v.FileSystem) $($v.Size), its rights were there already: $right"
}
# It gets its name when all of it has been written.
$out | Set-Content "$mark.new"
Move-Item "$mark.new" $mark -Force
