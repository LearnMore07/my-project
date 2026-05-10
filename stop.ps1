param(
    [int[]]$Ports = @(3000, 8787)
)

$ErrorActionPreference = "Continue"

function Stop-PortOwner {
    param([int]$Port)

    $owners = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue |
        Where-Object { $_.OwningProcess -gt 0 } |
        Select-Object -ExpandProperty OwningProcess -Unique

    foreach ($owner in $owners) {
        $process = Get-Process -Id $owner -ErrorAction SilentlyContinue
        if ($null -eq $process) {
            continue
        }

        Write-Host "Stopping port $Port owner: PID $owner ($($process.ProcessName))"
        Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue
    }
}

foreach ($port in $Ports) {
    Stop-PortOwner -Port $port
}

Write-Host "Done."
