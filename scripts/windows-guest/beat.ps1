# Started by guest.ps1. Says all the time, by the second serial port, that the machine is alive, for as long as the script $who runs.
param([int]$who)
if ($env:OS -ne 'Windows_NT' -and $env:GUEST_REHEARSAL -eq 'yes') {
  while (Get-Process -Id $who -ErrorAction SilentlyContinue) { [IO.File]::AppendAllText($env:GUEST_BEAT, "$(Get-Date -Format HH:mm:ss) alive, `n"); Start-Sleep 1 }
  exit
}
if ($env:COMPUTERNAME -ne 'DISPOSABLE') { exit 1 }
$p = $null
Add-Type -AssemblyName Microsoft.VisualBasic; $c = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
while (Get-Process -Id $who -ErrorAction SilentlyContinue) {
  try { if (-not $p) { $q = New-Object IO.Ports.SerialPort 'COM2', 115200; $q.WriteTimeout = 3000; $q.Open(); $p = $q } } catch { }
  try { $p.Write("$(Get-Date -Format HH:mm:ss) alive, $([int]($c.AvailablePhysicalMemory / 1MB)) MB free, mail: $([Diagnostics.Process]::GetProcessesByName('mail').Length)`n") } catch { }
  Start-Sleep 5
}
try { $p.Write("$(Get-Date -Format HH:mm:ss) the script has ended`n"); $p.Dispose() } catch { }
