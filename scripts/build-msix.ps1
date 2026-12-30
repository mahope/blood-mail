# Makes the package for Microsoft Store from the files of a release for Windows. It signs and publishes nothing.
#   scripts/build-msix.ps1 -From FOLDER -Out FILE.msix [-Name N -Publisher "CN=..." -PublisherName N]
# FOLDER has mail.exe, mail-app.exe and fonts, as scripts/build-release.sh packs them. The name and the publisher are those that Microsoft
# Store gives whoever publishes it. Without them they are invented, and the package is only for tests.
param(
    [Parameter(Mandatory)][string]$From,
    [Parameter(Mandatory)][string]$Out,
    [string]$Name = 'Example.BloodMail',
    [string]$Publisher = 'CN=Example Publisher',
    [string]$PublisherName = 'Example Publisher'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$version = [regex]::Match((Get-Content -Raw "$repo/program/program.blood"), 'pub const VERSION: str = "([0-9.]+)"').Groups[1].Value
if (-not $version) { throw 'cannot read the version' }

$kit = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\makeappx.exe" -ErrorAction SilentlyContinue | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
if (-not $kit) { throw 'makeappx.exe is not here. It comes with the Windows SDK' }

$stage = Join-Path ([IO.Path]::GetTempPath()) ("msix-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory "$stage\pictures" | Out-Null
try {
    foreach ($f in 'mail.exe', 'mail-app.exe', 'LICENSE.txt', 'LICENSE-libsodium.txt', 'LICENSE-engine.txt') { Copy-Item "$From\$f" $stage }
    Copy-Item -Recurse "$From\fonts" "$stage\fonts"

    # The pictures are made from the icon, so there is one of it.
    Add-Type -AssemblyName System.Drawing
    $icon = [Drawing.Image]::FromFile((Resolve-Path "$repo/app/icon/app.png"))
    try {
        foreach ($p in @{ n = 'store'; s = 50 }, @{ n = 'square44'; s = 44 }, @{ n = 'square44.targetsize-32_altform-unplated'; s = 32 }, @{ n = 'square150'; s = 150 }) {
            $b = New-Object Drawing.Bitmap $p.s, $p.s
            $g = [Drawing.Graphics]::FromImage($b)
            $g.InterpolationMode = 'HighQualityBicubic'
            $g.DrawImage($icon, 0, 0, $p.s, $p.s)
            $g.Dispose()
            $b.Save("$stage\pictures\$($p.n).png", [Drawing.Imaging.ImageFormat]::Png)
            $b.Dispose()
        }
    } finally { $icon.Dispose() }

    $text = Get-Content -Raw "$repo/packaging/msix/AppxManifest.xml"
    foreach ($w in @{ k = 'NAME'; v = $Name }, @{ k = 'PUBLISHER'; v = $Publisher }, @{ k = 'PUBLISHER_NAME'; v = $PublisherName }, @{ k = 'VERSION'; v = $version }) {
        $text = $text.Replace("@$($w.k)@", [Security.SecurityElement]::Escape($w.v))
    }
    if ($text -match '@[A-Z_]+@') { throw "the manifest still has $($Matches[0])" }
    [IO.File]::WriteAllText("$stage\AppxManifest.xml", $text, (New-Object Text.UTF8Encoding $false))

    # It checks the manifest against what Windows accepts.
    & $kit.FullName pack /o /d $stage /p $Out
    if ($LASTEXITCODE -ne 0) { throw "makeappx ended with $LASTEXITCODE" }
} finally { Remove-Item -Recurse -Force $stage }
