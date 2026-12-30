# Installs a package that scripts/build-msix.ps1 has made, uses it, and takes it away again. Only for a computer that is thrown away afterwards:
# it makes a certificate, and lets this computer trust it.
#   scripts/msix-test.ps1 -Package FILE.msix -Pictures FOLDER
param([Parameter(Mandatory)][string]$Package, [Parameter(Mandatory)][string]$Pictures)
$ErrorActionPreference = 'Stop'
if (-not $env:CI) { throw 'this changes what the computer trusts, so it only runs in CI' }
New-Item -ItemType Directory -Force $Pictures | Out-Null
$failed = @()
function Check([string]$what, [bool]$ok) {
    if ($ok) { Write-Host "ok    $what" } else { Write-Host "::error::$what"; $script:failed += $what }
}
function Wait-For([scriptblock]$what, [int]$seconds = 40) {
    $end = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $end) { if (& $what) { return $true }; Start-Sleep -Milliseconds 300 }
    $false
}
# What a program says, on both of its ways out. With 'Stop', this PowerShell would end the whole test at the first line that comes on the second.
function Said([string]$file, [string[]]$words) {
    $ErrorActionPreference = 'Continue'
    (& $file @words 2>&1 | ForEach-Object { "$_" }) -join ' '
}
function Save-Screen([string]$name) {
    try {
        Add-Type -AssemblyName System.Drawing, System.Windows.Forms
        $r = [Windows.Forms.Screen]::PrimaryScreen.Bounds
        $b = New-Object Drawing.Bitmap $r.Width, $r.Height
        $g = [Drawing.Graphics]::FromImage($b)
        $g.CopyFromScreen($r.Location, [Drawing.Point]::Empty, $r.Size)
        $b.Save("$Pictures\$name.png")
        $g.Dispose(); $b.Dispose()
    } catch { Write-Host "no picture: $_" }
}

# The certificate is made here, and is gone with this computer. Its name has to be the publisher in the manifest.
$cert = New-SelfSignedCertificate -Type Custom -Subject 'CN=Example Publisher' -KeyUsage DigitalSignature -FriendlyName 'only for this test' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(1) -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
$public = "$env:RUNNER_TEMP\test.cer"
Export-Certificate -Cert $cert -FilePath $public | Out-Null
Import-Certificate -FilePath $public -CertStoreLocation 'Cert:\LocalMachine\TrustedPeople' | Out-Null
$sign = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
& $sign.FullName sign /fd SHA256 /sha1 $cert.Thumbprint $Package
if ($LASTEXITCODE -ne 0) { throw "signtool ended with $LASTEXITCODE" }

# What an ordinary installation has. It is no real store, so a program that opened it would fail or change it.
$other = "$env:LOCALAPPDATA\mail"
$otherKey = "$env:APPDATA\mail"
New-Item -ItemType Directory -Force $other, $otherKey | Out-Null
[IO.File]::WriteAllText("$other\mail.db", 'the mail of the ordinary installation')
$before = (Get-FileHash "$other\mail.db").Hash

Add-AppxPackage -Path $Package
$p = Get-AppxPackage -Name 'Example.BloodMail'
Check 'it is installed' ($null -ne $p -and "$($p.Status)" -eq 'Ok')
$own = "$env:LOCALAPPDATA\Packages\$($p.PackageFamilyName)"
$alias = "$env:LOCALAPPDATA\Microsoft\WindowsApps\blood-mail.exe"

# The command line, as an agent would start it.
$version = (& $alias --version) -join ' '
Check "the command line answers: $version" ($LASTEXITCODE -eq 0 -and $version -eq "$($p.Version)".Substring(0, "$($p.Version)".LastIndexOf('.')))
$said = Said $alias 'status'
Check "it opens a store: $said" ($LASTEXITCODE -eq 0)
Check 'the store is in the folder of the package' (Test-Path "$own\LocalState\mail\mail.db")
foreach ($words in @('update'), @('update', '--check'), @('update', 'auto', 'on'), @('update', 'back')) {
    $said = Said $alias $words
    Check "'$words' is refused: $said" ($LASTEXITCODE -ne 0 -and $said -match 'Microsoft Store')
}
# With what would start another version from beside the program, there is still only this one.
$env:MAIL_STARTED = '9.9.9'
$again = (& $alias --version) -join ' '
Remove-Item Env:MAIL_STARTED
Check 'no other version is started' ($again -eq $version)

# The window.
function The-App { Get-Process 'mail-app' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$($p.InstallLocation)*" } }
Start-Process "shell:AppsFolder\$($p.PackageFamilyName)!App"
$shown = Wait-For { $x = The-App; $x -and ($x | Where-Object { $_.MainWindowHandle -ne 0 }) }
Check 'the window opens' $shown
if ($shown) {
    Start-Sleep -Seconds 4
    Save-Screen 'started'
    Check 'the window stays open' ($null -ne (The-App))
    $said = Said $alias 'status'
    Check "the command line asks the window: $said" ($LASTEXITCODE -eq 0)
    The-App | ForEach-Object { $_.CloseMainWindow() | Out-Null }
    Check 'the window closes' (Wait-For { -not (The-App) })
}
$log = Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Application Error' } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'mail(-app)?\.exe' }
Check 'nothing crashed' ($null -eq $log)
if ($log) { $log | ForEach-Object { Write-Host $_.Message } }

# What Windows has been told.
$told = Get-AppxPackageManifest $p
$kinds = @($told.Package.Applications.Application.Extensions.ChildNodes | Where-Object { $_.NodeType -eq 'Element' } | ForEach-Object { $_.Category })
foreach ($k in 'windows.startupTask', 'windows.protocol', 'windows.fileTypeAssociation', 'windows.appExecutionAlias') { Check "Windows knows of $k" ($kinds -contains $k) }
$links = @($told.Package.Applications.Application.Extensions.ChildNodes | Where-Object { $_.NodeType -eq 'Element' -and $_.Category -eq 'windows.protocol' } | ForEach-Object { $_.Protocol.Name })
Check "Windows knows both kinds of link: $links" ($links -contains 'mailto' -and $links -contains 'mid')
$run = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -ErrorAction SilentlyContinue
Check 'nothing was written to start with Windows' (-not ($run.PSObject.Properties | Where-Object { "$($_.Value)" -match 'mail' }))

# The ordinary one is as it was, and nothing is beside its files.
Check 'the store of the ordinary installation is as it was' ((Get-FileHash "$other\mail.db").Hash -eq $before -and @(Get-ChildItem -Force $other).Count -eq 1)
Check 'its key is as it was' (@(Get-ChildItem -Force $otherKey).Count -eq 0)
Check 'nothing was kept apart by Windows' (-not (Test-Path "$own\LocalCache\Local\mail") -and -not (Test-Path "$own\LocalCache\Roaming\mail"))

Remove-AppxPackage -Package $p.PackageFullName
Check 'it is gone' ($null -eq (Get-AppxPackage -Name 'Example.BloodMail') -and -not (Test-Path $alias))
Check 'its own mail is gone with it' (Wait-For { -not (Test-Path "$own\LocalState\mail\mail.db") } 20)
Check 'the ordinary one is still there' ((Get-FileHash "$other\mail.db").Hash -eq $before)

# What this made of it. The installer is tried on the same computer after this.
Remove-Item -Recurse -Force $other, $otherKey

if ($failed.Count) { throw "$($failed.Count) went wrong" }
