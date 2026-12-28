# Runs once, as administrator, at the end of the installation. From the next start on, go.cmd runs as the ordinary user.
if ($env:COMPUTERNAME -ne "DISPOSABLE") { exit 1 }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = @()
powercfg /change monitor-timeout-ac 0; powercfg /change standby-timeout-ac 0
# Off means off: without this the next start is not a cold one.
powercfg /hibernate off
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -Priority 5
# The disks for the stores are not in the machine yet. They get their letters and rights at the start where they are.
New-Item -ItemType Directory "$env:ProgramData\guest" -Force | Out-Null
Copy-Item "$here\disks.ps1" "$env:ProgramData\guest\disks.ps1" -Force
$a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$env:ProgramData\guest\disks.ps1`""
$p = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$out += Register-ScheduledTask -TaskName disks -Action $a -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal $p -Settings $s 2>&1 | Out-String
$a = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c for %d in (D E F G H I) do if exist %d:\go.cmd call %d:\go.cmd"
$t = New-ScheduledTaskTrigger -AtLogOn -User "test"; $t.Delay = "PT20S"
$p = New-ScheduledTaskPrincipal -UserId "test" -LogonType Interactive -RunLevel Limited
$out += Register-ScheduledTask -TaskName go -Action $a -Trigger $t -Principal $p -Settings $s 2>&1 | Out-String
# Then a user may make a link to a file, as people do who move their mail to another disk.
$out += reg add HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock /v AllowDevelopmentWithoutDevLicense /t REG_DWORD /d 1 /f 2>&1 | Out-String
# A machine that was cut off starts as always, and does not ask what is to be done.
$out += bcdedit /set "{default}" recoveryenabled no 2>&1 | Out-String
$out += bcdedit /set "{default}" bootstatuspolicy ignoreallfailures 2>&1 | Out-String
$out += "processor: $((Get-CimInstance Win32_Processor).Name), $env:PROCESSOR_ARCHITECTURE, $((Get-CimInstance Win32_OperatingSystem).Caption)"
if (@(Get-ScheduledTask -TaskName disks, go -ErrorAction SilentlyContinue).Count -eq 2 -and (Test-Path "$env:ProgramData\guest\disks.ps1")) { $out += "setup: done" }
$out | Set-Content "$here\setup.txt"
Start-Sleep 5
Stop-Computer -Force
