# What a screen reader gets from the window on Windows: the names and roles through UI Automation, and what NVDA says about them.
#   scripts\screen-reader.ps1 -Mail mail.exe -App mail-app.exe -Out DIR [-Nvda nvda.exe]
# Run it in Windows PowerShell, on a desktop that nobody uses: it presses keys. All mail in it is invented, and the store is its own.
# DIR gets tree.txt with every element, and with -Nvda also spoken.txt. It fails when something that can be pressed has no name, when a
# line of the list does not say what it is, or when NVDA does not say it.
param([Parameter(Mandatory)][string]$Mail, [Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Out, [string]$Nvda = '')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms
$Mail = (Resolve-Path $Mail).Path
$App = (Resolve-Path $App).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$work = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $work | Out-Null
$store = "$work\mail.db"
$wrong = New-Object Collections.Generic.List[string]
$reader = $null
$window = $null

function Add-Message([int]$n, [string]$from, [string]$subject, [string]$text) {
    $date = [DateTime]::UtcNow.AddHours(-$n).ToString('ddd, d MMM yyyy HH:mm:ss', [Globalization.CultureInfo]::InvariantCulture) + ' +0000'
    [IO.File]::WriteAllText("$work\$n.eml", "From: $from`r`nTo: Me <me@example.com>`r`nDate: $date`r`nMessage-ID: <$n@example.com>`r`nSubject: $subject`r`n`r`n$text`r`n")
    $said = & $Mail --store $store import "$work\$n.eml" --account Home --address me@example.com --unread
    if ($LASTEXITCODE -ne 0) { throw "import: $said" }
}

# All elements of the window, each with its role, its name and whether it can be pressed.
function Get-Elements($root) {
    foreach ($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)) {
        $presses = $null
        [pscustomobject]@{
            Role = $e.Current.ControlType.ProgrammaticName -replace '^ControlType\.', ''
            Name = $e.Current.Name
            Presses = $e.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$presses)
            Focus = $e.Current.HasKeyboardFocus
        }
    }
}

function Wait-For([string]$what, [scriptblock]$there, [int]$seconds = 60) {
    $until = [DateTime]::UtcNow.AddSeconds($seconds)
    while ([DateTime]::UtcNow -lt $until) {
        $got = & $there
        if ($got) { return $got }
        Start-Sleep -Milliseconds 300
    }
    throw "waited for: $what"
}

function Send-Key([string]$keys) {
    [Windows.Forms.SendKeys]::SendWait($keys)
    Start-Sleep -Milliseconds 1200
}

# Every page is looked at in the same way.
function Test-Page([string]$page, [string[]]$names) {
    $all = @(Get-Elements $root)
    "== $page" | Add-Content -Encoding UTF8 "$Out\tree.txt"
    $all | ForEach-Object { "$($_.Role)$(if ($_.Presses) { ' *' })$(if ($_.Focus) { ' <' })`t$($_.Name)" } | Add-Content -Encoding UTF8 "$Out\tree.txt"
    foreach ($e in $all) { if (($e.Presses -or $e.Role -in 'Edit', 'CheckBox') -and -not $e.Name.Trim()) { $wrong.Add("${page}: a $($e.Role) has no name") } }
    foreach ($name in $names) { if (-not ($all | Where-Object { $_.Name -like $name })) { $wrong.Add("${page}: nothing is called $name") } }
}

try {
    Add-Message 1 'Ida Vinther <ida@example.test>' 'The boat hall drawings' 'The door is wider now.'
    Add-Message 5 'Bo Lindahl <bo@example.org>' 'Tools' 'I bring the ladder on Saturday.'

    if ($Nvda) {
        # Its own settings, without a voice: what it would say is in the log.
        New-Item -ItemType Directory "$work\nvda" | Out-Null
        [IO.File]::WriteAllText("$work\nvda\nvda.ini", "[general]`r`nshowWelcomeDialogAtStartup = False`r`n[update]`r`nautoCheck = False`r`naskedAllowUsageStats = True`r`n[speech]`r`nsynth = silence`r`n")
        $reader = Start-Process (Resolve-Path $Nvda).Path -ArgumentList '--minimal', '--disable-addons', '--log-level=12', "--log-file=`"$Out\nvda.log`"", "--config-path=`"$work\nvda`"" -PassThru
        $null = Wait-For 'NVDA' { (Test-Path "$Out\nvda.log") -and (Select-String -Quiet 'NVDA initialized' "$Out\nvda.log") } 90
    }

    $window = Start-Process $App -ArgumentList "`"$store`"" -PassThru
    $null = Wait-For 'the window' { $window.Refresh(); if ($window.HasExited) { throw "the app ended with $($window.ExitCode)" }; $window.MainWindowHandle -ne 0 }
    $root = [Windows.Automation.AutomationElement]::FromHandle($window.MainWindowHandle)
    $null = Wait-For 'the list' { @(Get-Elements $root) | Where-Object { $_.Name -like '*Ida Vinther*boat hall*' } }
    $null = (New-Object -ComObject WScript.Shell).AppActivate($window.Id)
    Start-Sleep -Seconds 1

    Test-Page 'list' 'Unread, Ida Vinther, The boat hall drawings,*', 'Unread, Bo Lindahl, Tools,*', 'Settings*'
    Send-Key 'j'
    Send-Key 'k'
    Send-Key '{ENTER}'
    Test-Page 'message' '*The door is wider now.*', 'Reply, key R', 'Archive, key E'
    Send-Key '^,'
    Test-Page 'settings' 'Find a setting', 'Light or dark: Dark', '*Keyboard shortcuts*'
    Send-Key '{ESC}'
    Send-Key '^k'
    Test-Page 'palette' '*Write a new message*'
    Send-Key '{ESC}'
    Send-Key 'c'
    Test-Page 'draft' 'To*', 'Subject*'

    if ($Nvda) {
        Start-Sleep -Seconds 2
        # A line in the log is "Speaking [LangChangeCommand ('en'), 'words', ...]". Only the words are of interest.
        $spoken = @(Get-Content -Encoding UTF8 "$Out\nvda.log" | Where-Object { $_ -match '^Speaking \[' })
        $spoken | Set-Content -Encoding UTF8 "$Out\spoken.txt"
        foreach ($words in 'Ida Vinther, The boat hall drawings', 'Bo Lindahl, Tools', 'Find a setting', 'Subject') {
            if (-not ($spoken | Where-Object { $_.Contains($words) })) { $wrong.Add("NVDA did not say: $words") }
        }
    }
} finally {
    foreach ($p in $window, $reader) { if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force } }
    Start-Sleep -Milliseconds 500
    Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
}
if ($wrong.Count) { $wrong | ForEach-Object { Write-Output "WRONG  $_" }; exit 1 }
Write-Output "every button and field has a name, and the pages say what they should$(if ($Nvda) { ', also through NVDA' })"
