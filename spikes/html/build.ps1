# Builds host.exe. Needs clang and a Windows SDK (with WRL). No Visual Studio project, nothing installed.
#   build.ps1 -Sdk <unpacked Microsoft.Web.WebView2 package> [-Clang clang.exe] [-Out folder]
param([Parameter(Mandatory)][string]$Sdk, [string]$Clang = 'clang', [string]$Out = "$env:TEMP\mailview-spike")
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force $Out | Out-Null
$native = "$Sdk\build\native"
$flags = '--target=x86_64-pc-windows-msvc', '-O2', '-Wall', '-DUNICODE', '-D_UNICODE', '-D_CRT_SECURE_NO_WARNINGS', '-fms-runtime-lib=static'
& $Clang -c @flags -std=c++20 -fms-extensions -isystem "$native\include" "$PSScriptRoot\mailview.cpp" -o "$Out\mailview.o"
if ($LASTEXITCODE) { exit 1 }
& $Clang -c @flags -UUNICODE -U_UNICODE -std=c17 "$PSScriptRoot\host.c" -o "$Out\host.o"
if ($LASTEXITCODE) { exit 1 }
& $Clang --target=x86_64-pc-windows-msvc -fms-runtime-lib=static -fuse-ld=lld -o "$Out\host.exe" "$Out\host.o" "$Out\mailview.o" `
    "$native\x64\WebView2LoaderStatic.lib" -luser32 -lgdi32 -lole32 -loleaut32 -lshlwapi -lshell32 -ladvapi32 -lversion -lruntimeobject `
    '-Wl,/SUBSYSTEM:WINDOWS' '-Wl,/ENTRY:mainCRTStartup'
if ($LASTEXITCODE) { exit 1 }
Get-Item "$Out\host.exe" | ForEach-Object { "$($_.Name) $($_.Length) bytes" }
