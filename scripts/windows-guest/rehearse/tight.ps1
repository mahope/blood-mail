# What stands at the end of the guest's large.ps1 in rehearse-tight.sh, where the real programs for Linux work on disks that are really full. Only
# what is another thing there is written over: how a disk says how much room it has, the names of the programs, and how one of them is found.
function Room($top) { return (New-Object IO.DriveInfo $top).AvailableFreeSpace }
function LeaveRoom($top, $bytes) {
  FreeRoom $top; $fill = (Room $top) - $bytes; if ($fill -le 0) { throw "there are only $(Room $top) bytes free on the disk, and $bytes are asked for" }
  [void](& fallocate -l "$fill" (J $top 'fill')); if ($LASTEXITCODE) { throw 'the disk could not be filled' }
  $is = Room $top; if ([Math]::Abs($is - $bytes) -gt 4MB) { throw "$is bytes are free on the disk, and not $bytes" }
}
# The installed version begins the new one from a file that it has open, so its path is not to be seen. No other program here is begun like that.
function ArgOf($id) { try { ([IO.File]::ReadAllText("/proc/$id/cmdline") -split "`0")[0] } catch { '' } }
function PathOf($p) { $a = ArgOf $p.Id; if ($a -match '^/proc/self/fd/[0-9]+$') { "versions/$NEW/mail" } else { $a } }
function Ours {
  foreach ($d in [IO.Directory]::GetDirectories('/proc')) {
    $id = [IO.Path]::GetFileName($d); if ($id -notmatch '^[0-9]+$') { continue }
    if ((ArgOf $id) -match '/mail$|^/proc/self/fd/[0-9]+$') { try { [Diagnostics.Process]::GetProcessById([int]$id) } catch { } }
  }
}
$launchGuest = ${function:Launch}
function Launch($exe, $list) { & $launchGuest ($exe -replace 'mail\.exe$', 'mail') $list }
