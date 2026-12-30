# Installs the program with the installer that scripts/build-setup.ps1 has made, uses it, and takes it away again. Only for a computer that is thrown
# away afterwards: it uses the mail of the user that runs it, and fills it with invented mail.
#   scripts/setup-test.ps1 -Setup FILE.exe -Pictures FOLDER
param([Parameter(Mandatory)][string]$Setup, [Parameter(Mandatory)][string]$Pictures)
$ErrorActionPreference = 'Stop'
if (-not $env:CI) { throw 'this uses the mail of the user, so it only runs in CI' }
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
function Run([string]$file, [string[]]$words) { (Start-Process $file -ArgumentList $words -Wait -PassThru).ExitCode }
function Value([string]$key, [string]$name = '(default)') { try { (Get-ItemProperty "HKCU:\$key" -ErrorAction Stop).$name } catch { $null } }

$app = "$env:LOCALAPPDATA\Programs\Blood Mail"
$link = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Blood Mail.lnk"
$id = 'io.github.mahope.blood-mail'
$store = "$env:LOCALAPPDATA\mail"
$chosen = Value 'Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto\UserChoice' 'ProgId'
$quiet = '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'

$setup = (Resolve-Path $Setup).Path
$code = Run $setup ($quiet + "/LOG=`"$Pictures\install.log`"")
Check "the installer ends well: $code" ($code -eq 0)
Check 'the programs are there' ((Test-Path "$app\mail.exe") -and (Test-Path "$app\mail-app.exe") -and (Test-Path "$app\fonts\*.ttf"))
$version = (& "$app\mail.exe" --version) -join ' '
Check "the command line answers: $version" ($LASTEXITCODE -eq 0)
$entry = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' | Where-Object { $_.DisplayName -eq 'Blood Mail' }
Check 'Windows has it among the installed apps' ($null -ne $entry -and $entry.DisplayVersion -eq $version)

# The shortcut, and the name in it that messages with buttons need.
Check 'there is a shortcut in the Start menu' (Test-Path $link)
$folder = (New-Object -ComObject Shell.Application).Namespace((Split-Path $link))
$has = $folder.ParseName((Split-Path $link -Leaf)).ExtendedProperty('System.AppUserModel.ID')
Check "it has the name of the program: $has" ($has -eq $id)
Check 'nothing is on the desktop' (-not (Test-Path "$([Environment]::GetFolderPath('Desktop'))\Blood Mail.lnk"))

# What Windows can offer, and that nothing was taken over.
$known = Value 'Software\RegisteredApplications' 'Blood Mail'
Check "it is among the programs that can be chosen: $known" ($known -and (Value "$known\URLAssociations" 'mailto') -eq 'BloodMail.mailto' -and (Value "$known\URLAssociations" 'mid') -eq 'BloodMail.mid' -and (Value "$known\FileAssociations" '.eml') -eq 'BloodMail.eml')
Check 'the command for links is the program' ((Value 'Software\Classes\BloodMail.mailto\shell\open\command') -eq "`"$app\mail-app.exe`" `"%1`"")
Check 'what opens mail was not changed' ((Value 'Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto\UserChoice' 'ProgId') -eq $chosen)

# Invented mail, and a program that stays beside the clock and tells about new mail.
function Letter([int]$n) {
    $f = "$env:RUNNER_TEMP\letter-$n.eml"
    [IO.File]::WriteAllText($f, "From: Bo Lindahl <bo@example.test>`r`nTo: ann@example.com`r`nMessage-ID: <letter$n@example.test>`r`nSubject: The door $n`r`nDate: $((Get-Date).ToUniversalTime().ToString('ddd, dd MMM yyyy HH:mm:ss', [Globalization.CultureInfo]::InvariantCulture)) +0000`r`n`r`nIt is number $n.`r`n")
    $f
}
$said = Said "$app\mail.exe" 'import', (Letter 1)
Check "it takes mail in: $said" ($LASTEXITCODE -eq 0 -and (Test-Path "$store\mail.db"))
[IO.File]::WriteAllText("$store\mail.db.choices", "stays yes`nstay-told yes`ntelling all`ntell-texts yes`n")

function The-App { Get-Process 'mail-app' -ErrorAction SilentlyContinue }
Start-Process $link
$shown = Wait-For { The-App | Where-Object { $_.MainWindowHandle -ne 0 } }
Check 'the window opens from the shortcut' $shown
Start-Sleep -Seconds 4
Save-Screen 'installed'
Check 'the installer waits while it runs' ((Run $setup $quiet) -ne 0)
Check 'and so does taking it away' ((Run "$app\unins000.exe" $quiet) -ne 0 -and (Test-Path "$app\mail-app.exe"))

# A link opens a draft in the window that is there.
Start-Process "$app\mail-app.exe" -ArgumentList '"mailto:eva@example.test?subject=Boat"'
$drafted = Wait-For { (Said "$app\mail.exe" 'drafts') -match 'Boat' } 20
Save-Screen 'link'
Check 'a link that writes to somebody begins a draft' $drafted

# The message about new mail comes when the window is closed.
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null
function Toasts { @([Windows.UI.Notifications.ToastNotificationManager]::History.GetHistory($id)) }
The-App | ForEach-Object { $_.CloseMainWindow() | Out-Null }
Check 'the window closes and the program stays' ((Wait-For { -not (The-App | Where-Object { $_.MainWindowHandle -ne 0 }) }) -and $null -ne (The-App))
Start-Sleep -Seconds 3
$said = Said "$app\mail.exe" 'import', (Letter 2)
$told = Wait-For { (Toasts).Count -gt 0 } 30
Save-Screen 'message'
Check "a message about new mail comes: $said" $told
if ($told) {
    $xml = (Toasts)[0].Content.GetXml()
    Check "it has its buttons: $xml" ($xml -match 'Bo Lindahl' -and $xml -match 'arguments="read \d+"' -and $xml -match 'arguments="archive \d+"')
    # There is no bin in mail that was only taken in from files.
    Check 'it has no Delete without a bin' ($xml -notmatch 'arguments="delete')
}
# The button itself, as a screen reader presses it. A machine without the banner on the screen says so, and that is no fault of the program.
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$button = $null
$null = Wait-For {
    $name = New-Object Windows.Automation.PropertyCondition ([Windows.Automation.AutomationElement]::NameProperty), 'Archive'
    foreach ($w in [Windows.Automation.AutomationElement]::RootElement.FindAll('Children', [Windows.Automation.Condition]::TrueCondition)) {
        if ($w.Current.ClassName -ne 'Windows.UI.Core.CoreWindow') { continue }
        $script:button = $w.FindFirst('Descendants', $name)
        if ($script:button) { return $true }
    }
    $false
} 6
if ($button) {
    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    Check 'Archive in the message archives that mail' (Wait-For { (Said "$app\mail.exe" 'list') -notmatch 'The door 2' } 20)
    Check 'and leaves the other one' ((Said "$app\mail.exe" 'list') -match 'The door 1')
} else { Write-Host '::notice::the banner was not on the screen, so its button was not pressed' }

# Quit, as the icon and an orderly end do.
Add-Type -Namespace T -Name U -MemberDefinition '[DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l); [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, System.Text.StringBuilder b, int n); public delegate bool Each(IntPtr h, IntPtr l); [DllImport("user32.dll")] public static extern bool EnumWindows(Each e, IntPtr l);'
$hidden = New-Object Collections.ArrayList
$null = [T.U]::EnumWindows({ param($h, $l) $b = New-Object Text.StringBuilder 200; $null = [T.U]::GetClassNameW($h, $b, 200); if ("$b".StartsWith('mail.window.')) { $null = $hidden.Add($h) }; $true }, [IntPtr]::Zero)
foreach ($h in $hidden) { $null = [T.U]::PostMessageW($h, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) }
Check 'it quits when it is asked to' (Wait-For { -not (The-App) } 20)
Check 'its messages are gone with it' ((Toasts).Count -eq 0)
$log = Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Application Error' } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'mail(-app)?\.exe' }
Check 'nothing crashed' ($null -eq $log)
if ($log) { $log | ForEach-Object { Write-Host $_.Message } }

# Over itself, as a newer one is.
Check 'it can be installed again' ((Run $setup $quiet) -eq 0)

# What the program writes when the owner has it start with Windows, and what it puts beside itself.
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
Set-ItemProperty $run 'Blood Mail' "`"$app\mail-app.exe`" --tray"
New-Item -ItemType Directory -Force "$app\versions\9.9.9" | Out-Null
[IO.File]::WriteAllText("$app\versions\9.9.9\update.txt", 'x')
# The program that takes it away starts a copy of itself, and ends before that one.
$code = Run "$app\unins000.exe" ($quiet + "/LOG=`"$Pictures\uninstall.log`"")
Check "taking it away ends well: $code" ($code -eq 0)
Check 'its folder is gone' (Wait-For { -not (Test-Path $app) } 20)
Check 'the shortcut is gone' (-not (Test-Path $link))
$left = @('Software\Classes\BloodMail.mailto', 'Software\Classes\BloodMail.mid', 'Software\Classes\BloodMail.eml', 'Software\Clients\Mail\Blood Mail' | Where-Object { Test-Path "HKCU:\$_" })
Check "Windows has forgotten it: $left" ($left.Count -eq 0 -and -not (Value 'Software\RegisteredApplications' 'Blood Mail') -and -not (Value 'Software\Microsoft\Windows\CurrentVersion\Run' 'Blood Mail'))
Check 'the mail is still there' (Test-Path "$store\mail.db")

if ($failed.Count) { throw "$($failed.Count) went wrong" }
