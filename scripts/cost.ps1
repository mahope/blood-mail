# Every ten seconds: how much time the processes have used, and how much memory they have. In milliseconds and megabytes.
$t = [Diagnostics.Stopwatch]::StartNew()
while ($true) {
    foreach ($p in Get-CimInstance Win32_Process -Filter "Name='mail.exe' OR Name='bench.exe' OR Name='MsMpEng.exe'") {
        $what = if ($p.Name -ne 'mail.exe') { $p.Name } elseif ($p.CommandLine -like '*read-files*') { 'files' } elseif ($p.CommandLine -like '*search-mail*') { 'search' } else { 'daemon' }
        "{0} {1} {2} user {3} kernel {4} memory {5} most {6} read {7} written {8}" -f [int]$t.Elapsed.TotalSeconds, $what, $p.ProcessId, [long]($p.UserModeTime / 10000), [long]($p.KernelModeTime / 10000), [long]($p.WorkingSetSize / 1e6), [long]($p.PeakWorkingSetSize / 1000), [long]($p.ReadTransferCount / 1e6), [long]($p.WriteTransferCount / 1e6)
    }
    Start-Sleep 10
}
