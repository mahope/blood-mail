# Makes the installer for Windows from the files of a release. It signs and publishes nothing.
#   scripts/build-setup.ps1 -From FOLDER -Out FOLDER [-Publisher NAME]
# FOLDER has mail.exe, mail-app.exe and fonts, as scripts/build-release.sh packs them. The publisher is who Windows says it is from, and is invented
# when nobody says. It needs Inno Setup 6, which the machines at GitHub have.
param(
    [Parameter(Mandatory)][string]$From,
    [Parameter(Mandatory)][string]$Out,
    [string]$Publisher = 'Example Publisher'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$program = Get-Content -Raw "$repo/program/program.blood"
function Constant([string]$name) {
    $v = [regex]::Match($program, "pub const ${name}: str = `"([^`"]+)`"").Groups[1].Value
    if (-not $v) { throw "cannot read $name" }
    $v
}
$version = Constant 'VERSION'
# The installer and the program have to call it the same, or Windows shows no messages with buttons.
$script = Get-Content -Raw "$repo/packaging/windows/setup.iss"
foreach ($p in @{ d = 'Title'; c = 'TITLE' }, @{ d = 'Identity'; c = 'IDENTITY' }, @{ d = 'Kind'; c = 'KIND' }) {
    if (-not $script.Contains("#define $($p.d) `"$(Constant $p.c)`"")) { throw "packaging/windows/setup.iss has another $($p.d) than program/program.blood" }
}

$compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $compiler)) { throw 'Inno Setup 6 is not here' }
New-Item -ItemType Directory -Force $Out | Out-Null
$name = "$(Constant 'NAME')-$version-windows-x64-setup"
& $compiler /Qp "/DVersion=$version" "/DPublisher=$Publisher" "/DFrom=$((Resolve-Path $From).Path)" "/DIcon=$((Resolve-Path "$repo/app/icon/app.ico").Path)" "/DOutDir=$((Resolve-Path $Out).Path)" "/DOutName=$name" "$repo\packaging\windows\setup.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup ended with $LASTEXITCODE" }
Get-Item "$Out\$name.exe" | Format-Table Name, Length
