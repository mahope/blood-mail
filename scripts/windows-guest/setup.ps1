# Runs once, as administrator, at the end of the installation. From the next start on, go.cmd runs as the ordinary user.
if ($env:COMPUTERNAME -ne "DISPOSABLE") { exit 1 }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$v = Get-Volume | Where-Object FileSystemLabel -eq "SMALL"
if (-not $v.DriveLetter) { $v | Get-Partition | Add-PartitionAccessPath -AssignDriveLetter; $v = Get-Volume | Where-Object FileSystemLabel -eq "SMALL" }
$out = @("small disk: $($v.DriveLetter) $($v.FileSystem) $($v.Size)")
$out += & icacls "$($v.DriveLetter):\" /inheritance:r /grant "test:(OI)(CI)F" /grant "*S-1-5-18:(OI)(CI)F" /grant "*S-1-5-32-544:(OI)(CI)F" 2>&1 | Out-String
powercfg /change monitor-timeout-ac 0; powercfg /change standby-timeout-ac 0
# Off means off: without this the next start is not a cold one.
powercfg /hibernate off
$a = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c for %d in (D E F G H I) do if exist %d:\go.cmd call %d:\go.cmd"
$t = New-ScheduledTaskTrigger -AtLogOn -User "test"; $t.Delay = "PT20S"
$p = New-ScheduledTaskPrincipal -UserId "test" -LogonType Interactive -RunLevel Limited
$out += Register-ScheduledTask -TaskName go -Action $a -Trigger $t -Principal $p -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -Priority 5) 2>&1 | Out-String
$out += "processor: $((Get-CimInstance Win32_Processor).Name), $env:PROCESSOR_ARCHITECTURE, $((Get-CimInstance Win32_OperatingSystem).Caption)"
$out | Set-Content "$here\setup.txt"
Start-Sleep 5
Stop-Computer -Force
